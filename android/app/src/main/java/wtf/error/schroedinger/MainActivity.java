package wtf.error.schroedinger;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Intent;
import android.content.res.AssetManager;
import android.net.ConnectivityManager;
import android.net.LinkProperties;
import android.net.Uri;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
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
import java.util.function.Consumer;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

public final class MainActivity extends Activity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private final List<Button> actions = new ArrayList<>();
    private static final int EXPORT_ZIP = 1001;
    private static final int IMPORT_ZIP = 1002;
    private static final int IMPORT_LIBRARY = 1003;
    private static final int EXPORT_BACKUP = 1004;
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
        title.setTextSize(23);
        content.addView(title);
        TextView subtitle = new TextView(this);
        subtitle.setText("WHO ARE YOU? · Lokal & offline-fähig");
        subtitle.setTextColor(Color.rgb(229, 232, 223));
        subtitle.setTextSize(13);
        content.addView(subtitle);

        Button autopilotBtn = new Button(this);
        autopilotBtn.setText("0. Autopilot (Vollautomatische Löschung)");
        autopilotBtn.setOnClickListener(v -> autopilotDialog());
        content.addView(autopilotBtn);
        actions.add(autopilotBtn);

        Button privacy = new Button(this);
        privacy.setText("1. Prevention · DNS-Schutz prüfen");
        privacy.setOnClickListener(v -> dnsMenu());
        content.addView(privacy);
        actions.add(privacy);

        Button obfBtn = new Button(this);
        obfBtn.setText("2. Obfuscation · Google-Loop & Personas");
        obfBtn.setOnClickListener(v -> obfuscationMenu());
        content.addView(obfBtn);
        actions.add(obfBtn);

        Button studio = new Button(this);
        studio.setText("   ↳ Persona Studio & Snapshots");
        studio.setOnClickListener(v -> studioOrSnapshotMenu());
        content.addView(studio);
        actions.add(studio);

        Button gdpr = new Button(this);
        gdpr.setText("3. & 4. Erasure · DSGVO-Antrag wählen");
        gdpr.setOnClickListener(v -> gdprMenu());
        content.addView(gdpr);
        actions.add(gdpr);

        addAction(content, "Privacy Lab · Messwerte testen", "benchmark");

        output = new TextView(this);
        output.setTextColor(Color.rgb(229, 232, 223));
        output.setTextSize(15);
        output.setTextIsSelectable(true);
        output.setText(
            "Willkommen! Tippe oben auf einen der 4 Schritte:\n\n"
            + "1. Prevention: Prüfe deinen DNS-Schutz (AdGuard / Private DNS) unverbindlich.\n"
            + "2. Obfuscation: Erzeuge fiktive Personas oder verwalte eigene Snapshots.\n"
            + "3. & 4. Erasure: Wähle einen von 7 DSGVO-Anträgen (Auskunft, Löschung, Widerspruch…) und kopiere ihn direkt.\n"
            + "• Privacy Lab: Simuliert Profile ohne Netzwerkzugriff."
        );
        ScrollView scroll = new ScrollView(this);
        scroll.addView(output);
        content.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(content);
    }

    private void autopilotDialog() {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        int pad = Math.round(16 * getResources().getDisplayMetrics().density);
        form.setPadding(pad, pad, pad, pad);
        EditText nameBox = new EditText(this);
        nameBox.setHint("Name (für DSGVO-Anträge)");
        EditText emailBox = new EditText(this);
        emailBox.setHint("E-Mail-Adresse");
        EditText userBox = new EditText(this);
        userBox.setHint("Mail-Benutzer (falls anders als E-Mail)");
        EditText passBox = new EditText(this);
        passBox.setHint("App-Passwort (für Auto-Versand & IMAP)");
        passBox.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_PASSWORD);
        EditText smtpBox = new EditText(this);
        smtpBox.setHint("SMTP-Server (optional)");
        android.widget.CheckBox intlBox = new android.widget.CheckBox(this);
        intlBox.setText("Auch internationale Datenbroker einbeziehen");
        for (android.view.View v : new android.view.View[]{nameBox, emailBox, userBox, passBox, smtpBox, intlBox}) {
            form.addView(v);
        }
        new AlertDialog.Builder(this).setTitle("0. Autopilot starten")
            .setView(form)
            .setPositiveButton("Starten", (d, w) -> {
                String n = nameBox.getText().toString();
                String e = emailBox.getText().toString();
                String u = userBox.getText().toString();
                String p = passBox.getText().toString();
                String s = smtpBox.getText().toString();
                boolean intl = intlBox.isChecked();
                run((module, seed, data) -> module.callAttr("run_autopilot", seed, data, n, e, u, p, s, intl).toString());
            })
            .setNegativeButton("Abbrechen", null)
            .show();
    }

    private void obfuscationMenu() {
        String[] items = {
            "Google-Obfuscation (1 Runde jetzt senden)",
            "Google-Obfuscation-Loop starten (Hintergrund)",
            "Google-Obfuscation-Loop stoppen",
            "Loop-Status anzeigen",
            "Persona-Beispiele anzeigen"
        };
        new AlertDialog.Builder(this).setTitle("2. Obfuscation (Google)")
            .setItems(items, (d, i) -> {
                if (i == 0) run((module, seed, data) -> module.callAttr("obfuscate_real", seed, data, 3).toString());
                else if (i == 1) run((module, seed, data) -> module.callAttr("start_obf_loop", seed, data).toString());
                else if (i == 2) run((module, seed, data) -> module.callAttr("stop_obf_loop").toString());
                else if (i == 3) run((module, seed, data) -> module.callAttr("obf_loop_status").toString());
                else execute("sample");
            }).setNegativeButton("Schließen", null).show();
    }

    private void studioOrSnapshotMenu() {
        String[] items = {"Persona Studio (bearbeiten)", "Persona Snapshot Manager"};
        new AlertDialog.Builder(this).setTitle("Personas verwalten")
            .setItems(items, (d, i) -> {
                if (i == 0) studioMenu();
                else snapshotMenu();
            }).setNegativeButton("Schließen", null).show();
    }

    private void gdprMenu() {
        String[] keys = {"auskunft", "loeschung", "widerspruch-werbung", "berichtigung", "einschraenkung", "empfaenger-mitteilung", "beschwerde"};
        String[] labels = {
            "Auskunft (Art. 15 DSGVO)",
            "Löschung (Art. 17 DSGVO)",
            "Widerspruch Direktwerbung (Art. 21 DSGVO)",
            "Berichtigung (Art. 16 DSGVO)",
            "Einschränkung (Art. 18 DSGVO)",
            "Empfängerbenachrichtigung (Art. 19 DSGVO)",
            "Beschwerde Aufsichtsbehörde (Art. 77 DSGVO)"
        };
        new AlertDialog.Builder(this).setTitle("DSGVO-Antrag wählen")
            .setItems(labels, (d, i) -> executeDraft(keys[i]))
            .setNegativeButton("Schließen", null).show();
    }

    private void setBusy(boolean busy) {
        for (Button button : actions) button.setEnabled(!busy);
    }

    private void executeDraft(String action) {
        setBusy(true);
        worker.submit(() -> {
            try {
                if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
                String text = Python.getInstance().getModule("mobile").callAttr("draft_action", action).toString();
                runOnUiThread(() -> {
                    output.setText(text);
                    ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                    if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("DSGVO-Entwurf", text));
                    setBusy(false);
                });
            } catch (Throwable err) {
                runOnUiThread(() -> {
                    output.setText("Fehler: " + err.getMessage());
                    setBusy(false);
                });
            }
        });
    }

    private void addAction(LinearLayout content, String label, String action) {
        Button button = new Button(this);
        button.setText(label);
        button.setOnClickListener(view -> execute(action));
        content.addView(button);
        actions.add(button);
    }

    private void dnsMenu() {
        String[] keys = {"keep", "custom", "adguard-public", "adguard-family", "adguard-home", "hosts-export", "skip"};
        String[] labels = {"Bestehenden DNS unverändert beibehalten", "Eigenen DNS / Pi-hole / AdGuard Home verwenden",
            "Kostenlosen öffentlichen AdGuard DNS verwenden", "AdGuard Family Protection (optional)",
            "AdGuard Home einrichten (Anleitung)", "AdGuard + Telemetrie Hosts-Liste erzeugen (AdAway / PersonalDNSfilter)",
            "DNS-Einrichtung überspringen"};
        new AlertDialog.Builder(this).setTitle("DNS Setup – Vorschau")
            .setSingleChoiceItems(labels, 0, (dialog, index) -> {
                dialog.dismiss();
                String choice = keys[index];
                if (choice.equals("custom")) {
                    customDns();
                } else if (choice.equals("hosts-export")) {
                    run((module, seed, data) -> module.callAttr("export_adguard_hosts", data).toString(),
                        text -> output.setText(text));
                } else {
                    boolean publicDns = choice.equals("adguard-public") || choice.equals("adguard-family");
                    showDns(choice, publicDns ? "dot" : "dns", "", "", "");
                }
            }).setNegativeButton("Schließen", null)
            .setNeutralButton("Private DNS lesen", (dialog, item) -> readPrivateDns())
            .show();
    }

    private void customDns() {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        String[] protocols = {"dns", "dot", "doh"};
        Spinner selector = new Spinner(this);
        ArrayAdapter<String> adapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, protocols);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        selector.setAdapter(adapter);
        form.addView(selector);
        String[] hints = {"Primäre IPv4/IPv6-Adresse", "Sekundäre IPv4/IPv6-Adresse", "DoT-Hostname / DoH-URL"};
        EditText[] fields = new EditText[hints.length];
        for (int i = 0; i < fields.length; i++) {
            fields[i] = new EditText(this);
            fields[i].setSingleLine(true);
            fields[i].setHint(hints[i]);
            form.addView(fields[i]);
        }
        new AlertDialog.Builder(this).setTitle("Eigener Resolver – nur Vorschau").setView(form)
            .setNegativeButton("Abbrechen", null).setPositiveButton("Entwurf erzeugen", (dialog, item) ->
                showDns("custom", protocols[selector.getSelectedItemPosition()], fields[0].getText().toString(),
                        fields[1].getText().toString(), fields[2].getText().toString())).show();
    }

    private void showDns(String choice, String protocol, String primary, String secondary, String endpoint) {
        run((module, seed, data) -> module.callAttr("dns_preview_data", choice, protocol, primary, secondary, endpoint).toString(), text -> {
            try {
                JSONObject plan = new JSONObject(text);
                output.setText(plan.getString("display"));
                String hostname = plan.optString("dot_hostname", "");
                if (!hostname.isEmpty() && Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
                    new AlertDialog.Builder(this).setTitle("Android Private DNS")
                        .setMessage(hostname + "\n\nFalls du wechseln möchtest: Aktuellen Modus und Hostnamen notieren, "
                            + "in den Netzwerkeinstellungen Private DNS öffnen und den Hostnamen selbst eintragen. "
                            + "Die App ändert nichts. Der Resolver verarbeitet deine DNS-Anfragen.")
                        .setNegativeButton("Schließen", null)
                        .setNeutralButton("Hostname kopieren", (dialog, item) -> {
                            ClipboardManager clipboard = getSystemService(ClipboardManager.class);
                            if (clipboard != null) clipboard.setPrimaryClip(ClipData.newPlainText("Private DNS", hostname));
                        })
                        .setPositiveButton("Netzwerkeinstellungen öffnen", (dialog, item) -> networkSettings()).show();
                }
            } catch (JSONException error) {
                output.setText(text);
            }
        });
    }

    private void networkSettings() {
        try {
            startActivity(new Intent(Settings.ACTION_WIRELESS_SETTINGS));
        } catch (android.content.ActivityNotFoundException error) {
            output.setText("Bitte Netzwerkeinstellungen manuell öffnen. Keine Änderung durchgeführt.");
        }
    }

    private void readPrivateDns() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.P) {
            output.setText("Private DNS benötigt Android 9 oder neuer. Keine Änderung.");
            return;
        }
        ConnectivityManager manager = getSystemService(ConnectivityManager.class);
        LinkProperties properties = manager == null ? null : manager.getLinkProperties(manager.getActiveNetwork());
        if (properties == null) {
            output.setText("Kein aktives Netzwerk festgestellt. Private DNS unbekannt. Keine Änderung.");
            return;
        }
        String hostname = properties.getPrivateDnsServerName();
        output.setText("Aktives Netz · Private DNS: " + (properties.isPrivateDnsActive() ? "aktiv" : "nicht aktiv")
            + "\nKonfigurierter Host: " + (hostname == null ? "—" : hostname)
            + "\nLokale OS-Angabe, kein Filter- oder Verbindungstest. Keine Änderung.");
    }

    private void snapshot(String command, String a, String b, String c, Consumer<String> callback) {
        run((unused, seed, data) -> Python.getInstance().getModule("snapshot_mobile")
                .callAttr("run", seed, data, command, a, b, c).toString(), callback);
    }

    private void snapshotMenu() {
        snapshot("status", "", "", "", text -> {
            try {
                JSONObject state = new JSONObject(text);
                String[] choices = {"Offiziellen ERROR.WTF MCP ein-/ausschalten", "Verbindung / verfügbare Snapshots",
                    "Eigene oder Community-Quelle hinzufügen", "Download prüfen oder installieren",
                    "Installierte Bibliothek aktivieren", "Rollback", "Offline-Modus umschalten",
                    "Eigene Bibliothek (ZIP) importieren", "Aktive Bibliotheken sichern", "Eigene Personas bearbeiten / exportieren"};
                new AlertDialog.Builder(this).setTitle("Persona Snapshot Manager · " + (state.getBoolean("offline") ? "offline" : "optional online"))
                    .setMessage(state.getString("official") + "\nOhne MCP-Verbindung voll lokal nutzbar.")
                    .setPositiveButton("Aktionen", (d, w) -> new AlertDialog.Builder(this).setTitle("Snapshot-Aktionen")
                        .setItems(choices, (dialog, index) -> snapshotChoice(state, index)).show())
                    .setNegativeButton("Schließen", null).show();
            } catch (JSONException error) { output.setText(text); }
        });
    }

    private void snapshotChoice(JSONObject state, int index) {
        if (index == 0) {
            JSONArray rows = state.optJSONArray("sources");
            boolean on = rows != null && rows.optJSONObject(0).optBoolean("enabled");
            snapshot("official", on ? "off" : "on", "", "", null);
        } else if (index == 1) {
            snapshotPick(state.optJSONArray("sources"), "name", "MCP-Quelle wählen", (row) -> {
                if (!row.optBoolean("enabled")) { output.setText("Quelle ist deaktiviert, keine Verbindung."); return; }
                if (state.optBoolean("offline")) { output.setText("Offline-Modus aktiv, keine Verbindung."); return; }
                String source = row.optString("name");
                new AlertDialog.Builder(this).setTitle(row.optString("location"))
                    .setItems(new String[]{"Verbindung testen", "Snapshots anzeigen / herunterladen"}, (d, i) -> {
                        if (i == 0) snapshot("test", source, "", "", null);
                        else snapshot("list", source, "", "", text -> showVersions(source, text));
                    }).show();
            });
        } else if (index == 2) {
            snapshotSourceEditor();
        } else if (index == 3) {
            snapshotPick(state.optJSONArray("downloads"), "version", "Download wählen", (row) -> {
                String id = row.optString("id");
                new AlertDialog.Builder(this).setTitle(row.optString("version"))
                    .setItems(new String[]{"Integrität prüfen", "Installieren (nicht aktivieren)"}, (d, i) ->
                        snapshot(i == 0 ? "verify" : "install", id, "", "", null)).show();
            });
        } else if (index == 4) {
            snapshotPick(state.optJSONArray("installed"), "version", "Installierte Bibliothek wählen", (row) ->
                new AlertDialog.Builder(this).setTitle(row.optString("slot") + " " + row.optString("version"))
                    .setItems(new String[]{"Ausgewählte Quelle ersetzen", "Zusammenführen / parallel aktivieren"}, (d, i) ->
                        snapshot("activate", row.optString("id"), i == 0 ? "replace" : "merge", "", null)).show());
        } else if (index == 5) {
            snapshot("rollback", "", "", "", null);
        } else if (index == 6) {
            snapshot("offline", state.optBoolean("offline") ? "off" : "on", "", "", null);
        } else if (index == 7 || index == 8) {
            Intent intent = new Intent(index == 7 ? Intent.ACTION_OPEN_DOCUMENT : Intent.ACTION_CREATE_DOCUMENT);
            intent.addCategory(Intent.CATEGORY_OPENABLE);
            intent.setType("application/zip");
            if (index == 8) intent.putExtra(Intent.EXTRA_TITLE, "persona-bibliotheken.zip");
            startActivityForResult(intent, index == 7 ? IMPORT_LIBRARY : EXPORT_BACKUP);
        } else {
            studioMenu();
        }
    }

    private void snapshotPick(JSONArray rows, String key, String title, Consumer<JSONObject> selected) {
        if (rows == null || rows.length() == 0) { output.setText("Keine Einträge vorhanden."); return; }
        String[] names = new String[rows.length()];
        for (int i = 0; i < names.length; i++) {
            JSONObject row = rows.optJSONObject(i);
            names[i] = row.optString(key) + (row.has("source") ? " · " + row.optString("source") :
                        row.has("slot") ? " · " + row.optString("slot") : "");
        }
        new AlertDialog.Builder(this).setTitle(title).setItems(names, (d, i) -> selected.accept(rows.optJSONObject(i))).show();
    }

    private void showVersions(String source, String text) {
        try {
            JSONObject values = new JSONObject(text);
            snapshotPick(values.getJSONArray("items"), "version", "Neueste: " + values.optString("latest"), row -> {
                String version = row.optString("version");
                new AlertDialog.Builder(this).setTitle("Snapshot " + version)
                    .setItems(new String[]{"Vorschau", "Download (nur in diesem Profil speichern)"}, (d, i) ->
                        snapshot(i == 0 ? "preview" : "download", source, version, "", null)).show();
            });
        } catch (JSONException error) { output.setText(text); }
    }

    private void snapshotSourceEditor() {
        LinearLayout form = new LinearLayout(this);
        form.setOrientation(LinearLayout.VERTICAL);
        EditText name = new EditText(this);
        name.setHint("Lokaler Quellenname (ASCII)");
        EditText url = new EditText(this);
        url.setHint("https://…/mcp");
        form.addView(name); form.addView(url);
        new AlertDialog.Builder(this).setTitle("MCP-Quelle lokal speichern").setView(form)
            .setNegativeButton("Abbrechen", null)
            .setNeutralButton("Community", (d, i) -> snapshot("add", name.getText().toString().trim(), url.getText().toString().trim(), "community", null))
            .setPositiveButton("Eigener MCP", (d, i) -> snapshot("add", name.getText().toString().trim(), url.getText().toString().trim(), "own", null)).show();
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
                || (requestCode != IMPORT_ZIP && requestCode != EXPORT_ZIP
                    && requestCode != IMPORT_LIBRARY && requestCode != EXPORT_BACKUP)) return;
        Uri uri = intent.getData();
        if (!"content".equals(uri.getScheme())) return;
        if (requestCode == IMPORT_LIBRARY) {
            LinearLayout form = new LinearLayout(this);
            form.setOrientation(LinearLayout.VERTICAL);
            EditText slot = new EditText(this); slot.setText("eigene-bibliothek"); form.addView(slot);
            EditText version = new EditText(this); version.setText("1.0.0"); form.addView(version);
            new AlertDialog.Builder(this).setTitle("Bibliotheksname und Version").setView(form)
                .setNegativeButton("Abbrechen", null).setPositiveButton("Importieren", (dialog, which) -> {
                    String key = slot.getText().toString().trim();
                    String ver = version.getText().toString().trim();
                    snapshotTransfer(uri, false, key, ver);
                }).show();
            return;
        }
        if (requestCode == EXPORT_BACKUP) { snapshotTransfer(uri, true, "", ""); return; }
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

    private void snapshotTransfer(Uri uri, boolean backup, String slot, String version) {
        run((module, seed, data) -> {
            File stage = File.createTempFile("library-", ".zip", getCacheDir());
            PyObject manager = Python.getInstance().getModule("snapshot_mobile");
            try {
                if (backup) {
                    if (!stage.delete()) throw new IOException("Temporäre Datei konnte nicht vorbereitet werden.");
                    String result = manager.callAttr("run", seed, data, "backup", stage.getPath(), "", "").toString();
                    try (InputStream input = new java.io.FileInputStream(stage);
                         OutputStream out = getContentResolver().openOutputStream(uri, "wt")) {
                        copyBounded(input, out, 192_000_000);
                    }
                    return result;
                }
                try (InputStream input = getContentResolver().openInputStream(uri);
                     OutputStream out = new FileOutputStream(stage)) { copyBounded(input, out, 192_000_000); }
                return manager.callAttr("run", seed, data, "import", stage.getPath(), slot, version).toString();
            } finally { stage.delete(); }
        });
    }

    private static void copyBounded(InputStream input, OutputStream out) throws IOException {
        copyBounded(input, out, FILE_LIMIT);
    }

    private static void copyBounded(InputStream input, OutputStream out, long limit) throws IOException {
        if (input == null || out == null) throw new IOException("Kein Dokumentzugriff.");
        byte[] buffer = new byte[16384];
        long length = 0;
        for (int n; (n = input.read(buffer)) != -1;) {
            length += n;
            if (length > limit) throw new IOException("ZIP ist zu groß.");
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
        run(action, null);
    }

    private void run(Work action, Consumer<String> callback) {
        for (Button button : actions) button.setEnabled(false);
        output.setText("Lokale Verarbeitung …");
        worker.submit(() -> {
            String result;
            try {
                File seed = new File(getFilesDir(), "seed-v090-rc2");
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
                if (callback == null) output.setText(text);
                else callback.accept(text);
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
