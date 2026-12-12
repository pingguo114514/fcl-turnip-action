package com.fclturnip.action;

import android.app.Activity;
import android.os.Bundle;
import android.widget.TextView;

/**
 * The plugin carries nothing but the driver .so and its manifest metadata; FCL reads those when the
 * APK is installed. This activity only gives the icon something to open.
 */
public class MainActivity extends Activity {

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        TextView view = new TextView(this);
        view.setText("Plugin");
        setContentView(view);
    }
}
