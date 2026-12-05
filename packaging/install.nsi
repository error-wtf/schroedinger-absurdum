Unicode true
Name "Schroedinger Absurdum"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Schroedinger"
Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
!ifndef CORE
!error "Set CORE to the staged Python package"
!endif
!ifndef OUT
!error "Set OUT to the installer output path"
!endif
OutFile "${OUT}"
Section
  SetOutPath "$INSTDIR\app"
  File /r "${CORE}\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateDirectory "$SMPROGRAMS\Schroedinger"
  CreateShortcut "$SMPROGRAMS\Schroedinger\Schroedinger.lnk" "$INSTDIR\app\launchers\installed.cmd"
  CreateShortcut "$SMPROGRAMS\Schroedinger\Uninstall.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd
Section "Uninstall"
  Delete "$SMPROGRAMS\Schroedinger\Schroedinger.lnk"
  Delete "$SMPROGRAMS\Schroedinger\Uninstall.lnk"
  RMDir "$SMPROGRAMS\Schroedinger"
  RMDir /r "$INSTDIR\app"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
