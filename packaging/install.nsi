Unicode true
!include "MUI2.nsh"
!include "nsDialogs.nsh"

!ifndef CORE
!error "Set CORE to the staged Python package"
!endif
!ifndef OUT
!error "Set OUT to the installer output path"
!endif
!ifndef VERSION
!error "Set VERSION to the staged release version"
!endif

Name "Schroedinger Absurdum ${VERSION}"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Schroedinger"
OutFile "${OUT}"
VIProductVersion "1.0.0.0"
VIAddVersionKey "ProductName" "Schroedinger Absurdum"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileDescription" "SCHROEDINGER ABSURDUM 1.0.0 Privacy Suite Installer"
VIAddVersionKey "CompanyName" "ERROR.WTF"

!define MUI_ABORTWARNING
!define MUI_ICON "${CORE}\assets\icon.ico"
!define MUI_UNICON "${CORE}\assets\icon.ico"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${CORE}\public-release\LICENSE"
Page custom DnsInfo
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "German"
!insertmacro MUI_LANGUAGE "English"

LangString SetupTitle ${LANG_GERMAN} "DNS und lokale Voraussetzungen"
LangString SetupTitle ${LANG_ENGLISH} "DNS and local requirements"
LangString SetupDetails ${LANG_GERMAN} "Setup belässt DNS, VPN und Router unverändert. Kein Dienst, DNS-Produkt oder KI-Modell wird installiert. Voraussetzung: vorhandenes Python ab 3.9 mit Tk. Der DNS-Assistent im Privacy Center bietet eigenen oder vorhandenen DNS, freiwillige AdGuard-Optionen und Überspringen. Ein Wechsel zu einem Drittanbieter legt diesem DNS-Anfragen offen. Nutze bei Bedarf die Windows-Systemeinstellungen und sichere zuvor deinen Ausgangszustand."
LangString SetupDetails ${LANG_ENGLISH} "Setup leaves DNS, VPN and router settings unchanged. It installs no service, DNS product or AI model. Python 3.9 or later with Tk must already be installed. In Privacy Center you can keep or select your own DNS, consider optional AdGuard, or skip setup. A third-party DNS provider can see your DNS requests. Record the original settings before making any change in Windows Settings."

Function DnsInfo
  !insertmacro MUI_HEADER_TEXT "$(SetupTitle)" "SCHROEDINGER ABSURDUM"
  nsDialogs::Create 1018
  Pop $0
  StrCmp $0 error 0 +2
  Abort
  ${NSD_CreateLabel} 0 0 100% 95% "$(SetupDetails)"
  Pop $0
  nsDialogs::Show
FunctionEnd

Section "Schroedinger Absurdum" SecClient
  SectionIn RO
  SetShellVarContext current
  SetOutPath "$INSTDIR\app"
  File /r "${CORE}\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\Schroedinger"
  CreateShortcut "$SMPROGRAMS\Schroedinger\Schroedinger.lnk" "$INSTDIR\app\launchers\installed.cmd" "" "$INSTDIR\app\assets\icon.ico" 0
  CreateShortcut "$SMPROGRAMS\Schroedinger\Uninstall.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section /o "Desktop-Verknüpfung / Desktop shortcut" SecShortcut
  SetShellVarContext current
  CreateShortcut "$DESKTOP\Schroedinger.lnk" "$INSTDIR\app\launchers\installed.cmd" "" "$INSTDIR\app\assets\icon.ico" 0
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\Schroedinger.lnk"
  Delete "$SMPROGRAMS\Schroedinger\Schroedinger.lnk"
  Delete "$SMPROGRAMS\Schroedinger\Uninstall.lnk"
  RMDir "$SMPROGRAMS\Schroedinger"
  RMDir /r "$INSTDIR\app"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
