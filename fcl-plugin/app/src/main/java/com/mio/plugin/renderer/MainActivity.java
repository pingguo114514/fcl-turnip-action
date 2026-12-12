package com.mio.plugin.renderer;

import android.app.Activity;
import android.os.Bundle;
import android.widget.TextView;

/**
 * The plugin carries nothing but the driver .so and its manifest metadata; FCL reads those when the
 * APK is installed. This activity exists only so the APK has a launcher icon that explains itself.
 */
public class MainActivity extends Activity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        TextView view = new TextView(this);
        view.setPadding(64, 128, 64, 64);
        view.setTextSize(16f);
        view.setText(getString(R.string.app_name)
                + "\n\nThis is a FoldCraftLauncher driver plugin, not a normal app."
                + "\nOpen FCL, then 版本设置 → 驱动, and pick this driver.");
        setContentView(view);
    }
}
