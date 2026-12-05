package wtf.error.schroedinger;

import android.app.Activity;
import android.content.res.AssetManager;
import android.graphics.Color;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import com.chaquo.python.Python;
import com.chaquo.python.PyObject;
import com.chaquo.python.android.AndroidPlatform;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final List<Button> actions = new ArrayList<>();
    private TextView output;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setBackgroundColor(Color.rgb(25, 30, 27));
        int margin = Math.round(24 * getResources().getDisplayMetrics().density);
        content.setPadding(margin, margin * 2, margin, margin);
        TextView title = new TextView(this);
        title.setText("SCHRÖDINGER ABSURDUM");
        title.setTextColor(Color.rgb(219, 240, 178));
        title.setTextSize(25);
        content.addView(title);
        addAction(content, "Personas erzeugen", "sample");
        addAction(content, "Privacy Lab starten", "benchmark");
        addAction(content, "DSGVO-Auskunft vorbereiten", "draft");
        output = new TextView(this);
        output.setTextColor(Color.rgb(229, 232, 223));
        output.setTextSize(16);
        output.setTextIsSelectable(true);
        ScrollView scroll = new ScrollView(this);
        scroll.addView(output);
        content.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(content);
    }

    private void addAction(LinearLayout content, String label, String action) {
        Button button = new Button(this);
        button.setText(label);
        button.setOnClickListener(view -> execute(action));
        content.addView(button);
        actions.add(button);
    }

    private void execute(String action) {
        for (Button button : actions) button.setEnabled(false);
        output.setText("Lokale Verarbeitung …");
        worker.submit(() -> {
            String result;
            try {
                if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
                PyObject module = Python.getInstance().getModule("mobile");
                if ("sample".equals(action)) {
                    File seed = new File(getFilesDir(), "seed-v071");
                    File data = new File(getFilesDir(), "data");
                    File marker = new File(seed, ".complete");
                    if (!marker.exists()) {
                        copyAssets(getAssets(), "seed", seed);
                        if (!marker.createNewFile()) throw new IOException("Seed konnte nicht abgeschlossen werden.");
                    }
                    result = module.callAttr(action, seed.getAbsolutePath(),
                            data.getAbsolutePath()).toString();
                } else {
                    result = module.callAttr(action).toString();
                }
            } catch (Exception error) {
                result = error.getMessage();
            }
            final String text = result;
            runOnUiThread(() -> {
                if (isDestroyed()) return;
                output.setText(text);
                for (Button button : actions) button.setEnabled(true);
            });
        });
    }

    private void copyAssets(AssetManager assets, String path, File destination) throws IOException {
        String[] children = assets.list(path);
        if (children != null && children.length > 0) {
            if (!destination.isDirectory() && !destination.mkdirs()) throw new IOException("Seed-Ordner fehlt.");
            for (String child : children) copyAssets(assets, path + "/" + child, new File(destination, child));
        } else {
            try (InputStream input = assets.open(path); FileOutputStream output = new FileOutputStream(destination)) {
                byte[] buffer = new byte[16384];
                for (int count; (count = input.read(buffer)) != -1;) output.write(buffer, 0, count);
            }
        }
    }

    @Override protected void onDestroy() {
        worker.shutdownNow();
        super.onDestroy();
    }
}
