"""Generate offline German GDPR request templates with placeholders."""
import argparse

REQUESTS = {
    'auskunft': (
        'Auskunft nach Art. 15 DSGVO',
        'Bitte bestätigen Sie, ob Sie meine personenbezogenen Daten verarbeiten. Falls ja, '
        'bitte ich um eine Kopie dieser Daten und Informationen zu Zwecken, Datenkategorien, '
        'Empfängern, Speicherdauer oder deren Kriterien sowie zur Herkunft, soweit Sie die '
        'Daten nicht bei mir erhoben haben. Bitte teilen Sie mir gegebenenfalls auch die '
        'Informationen zu automatisierten Entscheidungen nach Art. 15 Abs. 1 Buchstabe h mit.',
    ),
    'berichtigung': (
        'Berichtigung nach Art. 16 DSGVO',
        'Ich bitte um Berichtigung des folgenden unrichtigen Datums: [betroffenes Datenfeld]. '
        'Der bisherige Inhalt lautet [bisheriger Wert]. Richtig ist [zutreffender Wert].',
    ),
    'loeschung': (
        'Löschung nach Art. 17 DSGVO',
        'Ich beantrage die Löschung folgender personenbezogener Daten: [betroffene Daten]. '
        'Der einschlägige Grund lautet: [Grund nach Art. 17 Abs. 1, beispielsweise Wegfall '
        'des Verarbeitungszwecks]. Bitte bestätigen Sie die Löschung oder erläutern Sie, '
        'auf welcher Grundlage einzelne Daten weiter verarbeitet werden.',
    ),
    'einschraenkung': (
        'Einschränkung der Verarbeitung nach Art. 18 DSGVO',
        'Ich beantrage die Einschränkung der Verarbeitung folgender personenbezogener Daten: '
        '[betroffene Daten]. Der einschlägige Grund nach Art. 18 Abs. 1 lautet: [Grund und '
        'kurze Begründung, etwa bestrittene Richtigkeit bis zum Abschluss der Prüfung]. '
        'Bitte bestätigen Sie die Einschränkung und unterrichten Sie mich, bevor Sie sie aufheben.',
    ),
    'empfaenger-mitteilung': (
        'Empfänger und Mitteilung nach Art. 19 DSGVO',
        'Bitte informieren Sie mich nach Art. 19 Satz 2 DSGVO über die Empfänger, denen '
        'Sie die betroffenen Daten offengelegt haben: [betroffene Daten und zugehörige '
        'Berichtigung nach Art. 16, Löschung nach Art. 17 Abs. 1 oder Einschränkung nach Art. 18]. '
        'Bitte teilen Sie den Empfängern die durchgeführte Maßnahme mit, soweit dies nicht '
        'unmöglich oder mit unverhältnismäßigem Aufwand verbunden ist.',
    ),
    'beschwerde': (
        'Beschwerde nach Art. 77 DSGVO',
        'Ich halte die folgende Verarbeitung meiner personenbezogenen Daten für einen möglichen '
        'Verstoß gegen die DSGVO: [Sachverhalt, relevante Zeitpunkte, verantwortliche Stelle '
        'und vermuteter Verstoß]. Falls vorhanden: [relevante bisherige Korrespondenz und '
        'erforderliche Nachweise]. Bitte informieren Sie mich über Stand und Ergebnis der Beschwerde.',
    ),
    'widerspruch-werbung': (
        'Widerspruch gegen Direktwerbung nach Art. 21 Abs. 2 DSGVO',
        'Ich widerspreche der Verarbeitung meiner personenbezogenen Daten für Direktwerbung, '
        'einschließlich Profilings, soweit es mit solcher Direktwerbung in Verbindung steht. '
        'Bitte bestätigen Sie die Umsetzung meines Widerspruchs.',
    ),
}


def render(action):
    title, body = REQUESTS[action]
    if action == 'beschwerde':
        recipient = '[zuständige Datenschutzaufsichtsbehörde]'
        reference = ''
    else:
        recipient = '[Verantwortlicher / Datenschutzkontakt]'
        reference = ('Zur Zuordnung meiner Anfrage: '
                     '[bereits bekannte Kontoreferenz oder E-Mail-Adresse, soweit erforderlich].\n\n')
    return (
        f'An {recipient}\n\nBetreff: {title}\n\n'
        f'Guten Tag,\n\n{body}\n\n{reference}'
        'Bitte antworten Sie über [Rückkanal].\n\nMit freundlichen Grüßen\n[Name]'
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=REQUESTS)
    print(render(parser.parse_args().action))


if __name__ == '__main__':
    main()
