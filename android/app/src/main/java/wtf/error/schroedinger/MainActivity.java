package wtf.error.schroedinger;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.AssetManager;
import android.net.Uri;
import android.graphics.Color;
import android.os.Bundle;
import android.widget.Button;
import android.widget.EditText;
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
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final List<Button> actions = new ArrayList<>();
    private static final int EXPORT_ZIP = 1001;
    private static final int IMPORT_ZIP = 1002;
    private static final long FILE_LIMIT = 8_100_000;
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
        Button studio = new Button(this);
        studio.setText("Persona Studio");
        studio.setOnClickListener(v -> studioMenu());
        content.addView(studio);
        actions.add(studio);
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

    private void studioMenu() {
        String[] choices = {"Erstellen", "Bearbeiten", "ZIP exportieren", "ZIP importieren"};
        new AlertDialog.Builder(this).setTitle("Persona Studio").setItems(choices, (dialog, choice) -> {
            if (choice < 2) {
                editor(choice == 1);
            } else {
                Intent intent = new Intent(choice == 2 ? Intent.ACTION_CREATE_DOCUMENT : Intent.ACTION_OPEN_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("application/zip");
                if (choice == 2) intent.putExtra(Intent.EXTRA_TITLE, "eigene-personas.zip");
                startActivityForResult(intent, choice == 2 ? EXPORT_ZIP : IMPORT_ZIP);
            }
        }).show();
    }

    private void editor(boolean replace) {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        String[] labels = {"Persona-ID", "Fiktive Biografie", "Fiktive Story", "Lokales Suchfragment"};
        EditText[] fields = new EditText[labels.length];
        for (int i = 0; i < fields.length; i++) {
            fields[i] = new EditText(this);
            fields[i].setSingleLine(true);
            fields[i].setHint(labels[i]);
            form.addView(fields[i]);
        }
        new AlertDialog.Builder(this).setTitle(replace ? "Persona bearbeiten" : "Persona erstellen").setView(form)
            .setNegativeButton("Abbrechen", null).setPositiveButton("Speichern", (dialog, choice) -> {
                String[] input = new String[fields.length];
                for (int i = 0; i < fields.length; i++) input[i] = fields[i].getText().toString();
                run((module, seed, data) -> module.callAttr("edit", seed, data, input[0],
                    input[1], input[2], input[3], replace).toString());
            }).show();
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent intent) {
        super.onActivityResult(requestCode, resultCode, intent);
        if (resultCode != RESULT_OK || intent == null || intent.getData() == null
                || (requestCode != IMPORT_ZIP && requestCode != EXPORT_ZIP)) return;
        Uri uri = intent.getData();
        if (!"content".equals(uri.getScheme())) return;
        run((module, seed, data) -> {
            File stage = File.createTempFile("studio-", ".zip", getCacheDir());
            try {
                if (requestCode == EXPORT_ZIP) {
                    // The shared export function refuses to overwrite an existing ZIP.
                    if (!stage.delete()) throw new IOException("Temporäre Datei konnte nicht vorbereitet werden.");
                    module.callAttr("export_zip", seed, data, stage.getPath());
                    try (InputStream input = new java.io.FileInputStream(stage);
                         OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
                        copyBounded(input, out);
                    }
                    return "Eigene Personas exportiert.";
                }
                try (InputStream input = getContentResolver().openInputStream(uri);
                     OutputStream out = new FileOutputStream(stage)) {
                    copyBounded(input, out);
                }
                return module.callAttr("import_zip", seed, data, stage.getPath()).toString();
            } finally { stage.delete(); }
        });
    }

    private static void copyBounded(InputStream input, OutputStream out) throws IOException {
        if (input == null || out == null) throw new IOException("Kein Dokumentzugriff.");
        byte[] buffer = new byte[16384];
        long length = 0;
        for (int n; (n = input.read(buffer)) != -1;) {
            length += n;
            if (length > FILE_LIMIT) throw new IOException("ZIP ist zu groß.");
            out.write(buffer, 0, n);
        }
    }

    private interface Work {
        String run(PyObject module, String seed, String data) throws Exception;
    }

    private void execute(String action) {
        run((module, seed, data) -> ("sample".equals(action)
            ? module.callAttr(action, seed, data) : module.callAttr(action)).toString());
    }

    private void run(Work action) {
        for (Button button : actions) button.setEnabled(false);
        output.setText("Lokale Verarbeitung …");
        worker.submit(() -> {
            String result;
            try {
                File seed = new File(getFilesDir(), "seed-v081-rc1");
                File data = new File(getFilesDir(), "data");
                synchronized (MainActivity.class) {
                    if (!Python.isStarted()) Python.start(new AndroidPlatform(getApplicationContext()));
                    File marker = new File(seed, ".complete");
                    if (!marker.exists()) {
                        copyAssets(getAssets(), "seed", seed);
                        if (!marker.createNewFile()) throw new IOException("Seed konnte nicht abgeschlossen werden.");
                    }
                }
                PyObject module = Python.getInstance().getModule("mobile");
                result = action.run(module, seed.getAbsolutePath(), data.getAbsolutePath());
            } catch (Exception error) {
                result = "Vorgang fehlgeschlagen: " + error.getMessage();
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
