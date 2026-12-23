#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
成片后处理流水线（与下载脚本分离，按需另起）：ffmpeg 抽帧 + 16kHz 单声道 wav，
可选 faster-whisper 转写。标准库 subprocess；ASR 依赖 faster_whisper，未装则跳过并提示。

产物落在成片旁的 `_post/`（或 --out 指定目录）：
  frames/frame_%04d.jpg   抽帧（默认每 6s 一帧）
  audio.wav               16kHz 单声道 16bit PCM（未 keep 时转写后删除）
  segments.jsonl          逐段转写记录（流式落盘，便于中断观测/续跑）
  asr.json / ep.srt / transcript.txt   转写结果（仅 --asr 且 faster_whisper 可用）

长片/低内存约定（见 references/pitfalls.md 第 25-28 条）：
  - 绕开 PyAV 解码，wave 标准库读 PCM；
  - 按固定 max_sec 均分切段（静音点可选传入，缺失走固定兜底），vad_filter 滤无语音段；
  - 流式按秒区间读切片，用完 del + gc，避免整段数组进内存；
  - 模型可由外部传入复用（批量排队只加载一次）；
  - transcript.txt 非空即视为该片完成，重跑自动跳过（断点续跑）。

用法:
  python postprocess.py --video ./001_xxx/video.mp4 --ffmpeg <ffmpeg路径> --ffprobe <ffprobe路径>
  python postprocess.py --video video.mp4 --asr --frame-every 6
  python postprocess.py --video video.mp4 --no-frame --no-audio   # 只转写

参数:
  --video        成片 mp4（必填）
  --out          产物目录（默认成片同级 _post）
  --ffmpeg/--ffprobe  可执行路径；留空在 PATH 查找
  --frame-every  抽帧间隔秒，默认 6
  --no-frame/--no-audio  跳过抽帧 / 抽音频
  --asr          启用 whisper 转写（需已装 faster_whisper）
  --model        whisper 模型名，默认 base（老 CPU 用 base/small，勿上 medium+）
  --max-sec      单段切段上限秒，默认 60
  --beam         beam_size，默认 1（老 CPU 提速；短片可按需调 5）
"""
import argparse
import gc
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402


def _which_or(p):
    return p or (shutil.which("ffmpeg") if os.path.basename(p or "") == "ffmpeg" else None)


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, timeout=600, text=True)
    if p.returncode != 0:
        raise RuntimeError(f"命令失败: {' '.join(cmd[:3])}...\n{p.stderr[:300]}")
    return p


def extract_frames(ffmpeg, video, frames_dir, every):
    os.makedirs(frames_dir, exist_ok=True)
    if any(f.endswith(".jpg") for f in os.listdir(frames_dir)):
        print("  帧已存在，跳过抽帧")
        return
    run([ffmpeg, "-y", "-i", video, "-vf", f"fps=1/{every}",
         "-q:v", "2", os.path.join(frames_dir, "frame_%04d.jpg")])
    n = len([f for f in os.listdir(frames_dir) if f.endswith(".jpg")])
    print(f"  抽帧 {n} 张（每 {every}s）")


def extract_audio(ffmpeg, video, wav):
    if os.path.exists(wav) and os.path.getsize(wav) > 1024:
        print("  音频已存在，跳过抽音频")
        return
    run([ffmpeg, "-y", "-i", video, "-vn", "-ac", "1", "-ar", "16000",
         "-sample_fmt", "s16", wav])
    print(f"  音频 {os.path.getsize(wav)//1024}KB -> {wav}")


def _srt_ts(sec):
    ms = int(round(sec * 1000))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, msm = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{msm:03d}"


def _load_wav_np(path):
    """标准库 wave 读整段 PCM wav → (采样率, float32 单声道数组)。绕开 PyAV 解码兼容问题。
    注意：长片请走 _read_chunk 流式切片，不要对整段调用本函数，避免逼近 OOM。"""
    import wave
    import numpy as np
    with wave.open(path, "rb") as w:
        n = w.getnframes()
        sr = w.getframerate()
        ch = w.getnchannels()
        sw = w.getsampwidth()
        raw = w.readframes(n)
    if sw == 2:
        data = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    elif sw == 1:
        data = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128.0) / 128.0
    else:
        data = np.frombuffer(raw, dtype=np.int32).astype(np.float32) / 2147483648.0
    if ch > 1:
        data = data.reshape(-1, ch).mean(axis=1)
    return sr, data


def _wav_meta(path):
    """读 wav 头：返回 (采样率, 总时长秒)，不解码整段音频。"""
    import wave
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        total = w.getnframes() / float(sr)
    return sr, total


def _plan_cuts(total, points, limit):
    """规划切段边界（内部切点，不含 0/total）。
    points 为静音点秒列表（可空）；落在静音点切，相邻区间仍超 limit 的再按 limit 均分兜底。"""
    import numpy as np
    pts = sorted({round(float(p), 3) for p in points if 0 < p < total})
    bounds = [0.0] + pts + [total]
    cuts = []
    for a, b in zip(bounds, bounds[1:]):
        if b - a <= limit:
            if b < total:
                cuts.append(round(b, 3))
        else:
            n = int(np.ceil((b - a) / limit))
            for k in range(1, n):
                cuts.append(round(a + (b - a) * k / n, 3))
    return cuts


def _read_chunk(wav_path, sr, o_s, o_e):
    """按秒区间流式读切片 → float32 单声道数组；用完即弃，不驻留整段。"""
    import wave
    import numpy as np
    with wave.open(wav_path, "rb") as w:
        w.setpos(int(o_s * sr))
        raw = w.readframes(max(1, int((o_e - o_s) * sr)))
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def transcribe(wav, model_name, out_dir, keep_wav=False, model=None,
               max_sec=60.0, beam=1, language="zh"):
    """转写单条成片。model 可外部传入复用；transcript.txt 非空视为已完成，直接跳过。"""
    import numpy as np  # noqa: F401

    txt = os.path.join(out_dir, "transcript.txt")
    if os.path.exists(txt) and os.path.getsize(txt) > 10:
        print("  已完成（transcript.txt 非空），跳过转写")
        return True

    try:
        from faster_whisper import WhisperModel  # noqa: F401
    except ImportError:
        print("  [SKIP] 未安装 faster_whisper，跳过转写；pip install faster-whisper 后重试")
        return False

    if model is None:
        model = WhisperModel(model_name, device="cpu", compute_type="int8")

    sr, total = _wav_meta(wav)
    cuts = _plan_cuts(total, [], max_sec)
    bounds = [0.0] + cuts + [total]
    bounds = [(a, b) for a, b in zip(bounds, bounds[1:]) if b - a > 0]
    print(f"  时长 {total/3600:.2f}h，切 {len(bounds)} 段（固定 {max_sec:.0f}s）")

    jsonl = os.path.join(out_dir, "segments.jsonl")
    all_segs, texts = [], []
    with open(jsonl, "w", encoding="utf-8") as jf:
        for i, (o_s, o_e) in enumerate(bounds, 1):
            chunk = _read_chunk(wav, sr, o_s, o_e)
            segments, _ = model.transcribe(chunk, language=language,
                                           beam_size=beam, vad_filter=True)
            for s in segments:
                t = s.text.strip()
                if not t:
                    continue
                rec = {"start": round(s.start + o_s, 3),
                       "end": round(s.end + o_s, 3), "text": t}
                all_segs.append(rec)
                texts.append(t)
                jf.write(json.dumps(rec, ensure_ascii=False) + "\n")
            jf.flush()
            del chunk, segments
            gc.collect()

    all_segs.sort(key=lambda r: r["start"])
    srt = []
    for i, r in enumerate(all_segs, 1):
        srt += [str(i), f"{_srt_ts(r['start'])} --> {_srt_ts(r['end'])}", r["text"], ""]
    with open(os.path.join(out_dir, "asr.json"), "w", encoding="utf-8") as f:
        json.dump({"language": language, "segments": all_segs}, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, "ep.srt"), "w", encoding="utf-8") as f:
        f.write("\n".join(srt))
    with open(txt, "w", encoding="utf-8") as f:
        f.write(" ".join(texts))

    print(f"  转写 {len(all_segs)} 段，语言={language}")
    if not keep_wav and os.path.exists(wav):
        os.remove(wav)
        print("  已删临时 wav")
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--ffmpeg", default="")
    ap.add_argument("--ffprobe", default="")
    ap.add_argument("--frame-every", type=float, default=6)
    ap.add_argument("--no-frame", action="store_true")
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--asr", action="store_true")
    ap.add_argument("--model", default="base")
    ap.add_argument("--max-sec", type=float, default=60.0)
    ap.add_argument("--beam", type=int, default=1)
    args = ap.parse_args()

    if not os.path.exists(args.video):
        print(f"[FAIL] 成片不存在: {args.video}")
        sys.exit(1)

    ffmpeg = args.ffmpeg or shutil.which("ffmpeg")
    ffprobe = args.ffprobe or shutil.which("ffprobe")
    if not ffmpeg:
        print("[FAIL] 未找到 ffmpeg，请用 --ffmpeg 指定路径")
        sys.exit(1)

    out = args.out or os.path.join(os.path.dirname(os.path.abspath(args.video)), "_post")
    os.makedirs(out, exist_ok=True)

    dur, w, h = common.probe_media(args.video, ffprobe)
    print(f"成片: {os.path.basename(args.video)}  时长={dur}s  画幅={w}x{h}")

    if not args.no_frame:
        extract_frames(ffmpeg, args.video, os.path.join(out, "frames"), args.frame_every)
    wav = os.path.join(out, "audio.wav")
    if not args.no_audio:
        extract_audio(ffmpeg, args.video, wav)

    if args.asr:
        if args.no_audio:
            print("[FAIL] --asr 需要音频，请去掉 --no-audio")
            sys.exit(1)
        transcribe(wav, args.model, out, keep_wav=args.no_audio,
                   max_sec=args.max_sec, beam=args.beam)

    print(f"\n结束，产物目录: {out}  时间 {common.now_str()}")


if __name__ == "__main__":
    main()
