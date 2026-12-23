package com.stv.launcher.activity;

import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.os.Bundle;
import android.os.Handler;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.AbsListView;
import android.widget.BaseAdapter;
import android.widget.GridView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.Date;
import java.util.List;
import java.util.Locale;

public class Launcher extends Activity {

    static class Item {
        String label;
        Drawable icon;
        Intent intent;
    }

    private GridView grid;
    private TextView clock;
    private TextView emptyView;
    private final List<Item> items = new ArrayList<Item>();
    private AppAdapter adapter;
    private final Handler handler = new Handler();
    private final SimpleDateFormat fmt = new SimpleDateFormat("HH:mm", Locale.US);
    private final Runnable tick = new Runnable() {
        @Override public void run() {
            if (clock != null) clock.setText(fmt.format(new Date()));
            handler.postDelayed(this, 15000);
        }
    };

    private int dp(int v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v,
                getResources().getDisplayMetrics());
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(0xFF0E1620);
        root.setPadding(dp(40), dp(20), dp(40), dp(16));

        LinearLayout bar = new LinearLayout(this);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        TextView title = new TextView(this);
        title.setText("极简桌面");
        title.setTextColor(0xFF8FA0AF);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        bar.addView(title, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        clock = new TextView(this);
        clock.setTextColor(0xFF8FA0AF);
        clock.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
        bar.addView(clock);
        root.addView(bar, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        grid = new GridView(this);
        grid.setNumColumns(5);
        grid.setHorizontalSpacing(dp(16));
        grid.setVerticalSpacing(dp(16));
        grid.setPadding(0, dp(20), 0, dp(8));
        grid.setSelector(new ColorDrawable(0xFFFF7A00));
        grid.setDrawSelectorOnTop(false);
        grid.setVerticalScrollBarEnabled(false);
        grid.setClipToPadding(false);
        grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);

        adapter = new AppAdapter();
        grid.setAdapter(adapter);
        grid.setOnItemClickListener(new GridView.OnItemClickListener() {
            @Override public void onItemClick(android.widget.AdapterView<?> parent, View view, int position, long id) {
                if (position < 0 || position >= items.size()) return;
                Intent it = items.get(position).intent;
                try {
                    startActivity(it);
                } catch (Throwable t) {
                }
            }
        });

        emptyView = new TextView(this);
        emptyView.setText("没有可启动的应用");
        emptyView.setTextColor(0xFF8FA0AF);
        emptyView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        emptyView.setGravity(Gravity.CENTER);
        emptyView.setVisibility(View.GONE);

        root.addView(emptyView, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(120)));
        root.addView(grid, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        setContentView(root);
        loadApps();
        handler.post(tick);
    }

    @Override
    protected void onResume() {
        super.onResume();
        loadApps();
        handler.removeCallbacks(tick);
        handler.post(tick);
    }

    @Override
    protected void onPause() {
        super.onPause();
        handler.removeCallbacks(tick);
    }

    @Override
    public void onBackPressed() {
        // 桌面不响应返回键，避免退出桌面
    }

    private void loadApps() {
        PackageManager pm = getPackageManager();
        Intent main = new Intent(Intent.ACTION_MAIN, null);
        main.addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> ris;
        try {
            ris = pm.queryIntentActivities(main, 0);
        } catch (Throwable t) {
            ris = new ArrayList<ResolveInfo>();
        }
        List<Item> list = new ArrayList<Item>();
        String selfPkg = getPackageName();
        for (ResolveInfo ri : ris) {
            if (ri == null || ri.activityInfo == null) continue;
            if (selfPkg.equals(ri.activityInfo.packageName)) continue;
            Item it = new Item();
            try {
                it.label = ri.loadLabel(pm).toString();
            } catch (Throwable t) {
                it.label = ri.activityInfo.name;
            }
            try {
                it.icon = ri.loadIcon(pm);
            } catch (Throwable t) {
                it.icon = null;
            }
            Intent i = new Intent(Intent.ACTION_MAIN);
            i.addCategory(Intent.CATEGORY_LAUNCHER);
            i.setClassName(ri.activityInfo.packageName, ri.activityInfo.name);
            i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
            it.intent = i;
            list.add(it);
        }
        Collections.sort(list, new Comparator<Item>() {
            @Override public int compare(Item a, Item b) {
                return String.valueOf(a.label).compareToIgnoreCase(String.valueOf(b.label));
            }
        });
        items.clear();
        items.addAll(list);
        adapter.notifyDataSetChanged();
        emptyView.setVisibility(items.isEmpty() ? View.VISIBLE : View.GONE);
    }

    private class AppAdapter extends BaseAdapter {
        @Override public int getCount() { return items.size(); }
        @Override public Object getItem(int position) { return items.get(position); }
        @Override public long getItemId(int position) { return position; }
        @Override public View getView(int position, View convertView, ViewGroup parent) {
            Tile t;
            if (convertView instanceof Tile) {
                t = (Tile) convertView;
            } else {
                t = new Tile(Launcher.this);
                t.setLayoutParams(new AbsListView.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT, dp(150)));
            }
            Item it = items.get(position);
            t.bind(it);
            return t;
        }
    }

    private static class Tile extends LinearLayout {
        private final ImageView icon;
        private final TextView label;

        Tile(Activity act) {
            super(act);
            setOrientation(VERTICAL);
            setGravity(Gravity.CENTER);
            setPadding(8, 12, 8, 12);
            icon = new ImageView(act);
            addView(icon, new LayoutParams(dp(64), dp(64)));
            label = new TextView(act);
            label.setTextColor(0xFFF2F5F7);
            label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16);
            label.setGravity(Gravity.CENTER);
            label.setSingleLine(true);
            LayoutParams lp = new LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            lp.topMargin = dp(10);
            addView(label, lp);
        }

        private int dp(int v) {
            return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v,
                    getResources().getDisplayMetrics());
        }

        void bind(Item it) {
            if (it.icon != null) {
                icon.setImageDrawable(it.icon);
                icon.setVisibility(View.VISIBLE);
            } else {
                icon.setVisibility(View.INVISIBLE);
            }
            label.setText(it.label);
        }
    }
}