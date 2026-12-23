Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
Name "ZimPLAY"
OutFile "Instalar ZimPLAY 1.2.1 x64.exe"
InstallDir "$LOCALAPPDATA\Programs\SiteParaZIMPublico"
RequestExecutionLevel user
SetCompressor /SOLID lzma
VIProductVersion "1.2.1.0"
VIAddVersionKey "ProductName" "ZimPLAY"
VIAddVersionKey "FileDescription" "Instalador do ZimPLAY"
VIAddVersionKey "FileVersion" "1.2.1"
VIAddVersionKey "LegalCopyright" "Distribuição de teste para uso autorizado"
AllowSkipFiles off
!define MUI_ICON "InternetOffline.ico"
!define MUI_UNICON "InternetOffline.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\SiteParaZIM.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir ZimPLAY"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "PortugueseBR"
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "Este instalador requer Windows de 64 bits (x64)."
    Abort
  ${EndIf}
FunctionEnd
; Ask to close the previous app normally before writing any files.
Function CheckPreviousInstallation
  check_again:
    IfFileExists "$INSTDIR\SiteParaZIM.exe" 0 free_to_install
    System::Call 'kernel32::CreateFileW(w "$INSTDIR\SiteParaZIM.exe", i 0x40000000, i 0, p 0, i 3, i 0x80, p 0) p .r0'
    StrCmp $0 -1 file_busy
    System::Call 'kernel32::CloseHandle(p r0)'
    Goto free_to_install
  file_busy:
    IfSilent end_install
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Não foi possível preparar a atualização. Se o ZimPLAY estiver aberto, deixe a tarefa terminar e feche a janela. Depois clique em Repetir. Se já estiver fechado, cancele para verificar o acesso à pasta." IDRETRY check_again
  end_install:
    SetErrorLevel 1
    Abort
  free_to_install:
FunctionEnd

Section "ZimPLAY"
  SetShellVarContext current
  Call CheckPreviousInstallation
  SetOutPath "$INSTDIR"
  File "SiteParaZIM.exe"
  File "motor.py"
  File "LEIA-ME.txt"
  File "LICENSE"
  File "AVISOS-TERCEIROS.txt"
  File "NSIS-COPYRIGHT.txt"
  Delete "$DESKTOP\Site para ZIM Público.lnk"
  Delete "$SMPROGRAMS\Site para ZIM Público\Site para ZIM Público.lnk"
  RMDir "$SMPROGRAMS\Site para ZIM Público"
  CreateDirectory "$SMPROGRAMS\ZimPLAY"
  CreateShortcut "$SMPROGRAMS\ZimPLAY\ZimPLAY.lnk" "$INSTDIR\SiteParaZIM.exe"
  CreateShortcut "$DESKTOP\ZimPLAY.lnk" "$INSTDIR\SiteParaZIM.exe"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "DisplayName" "ZimPLAY"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "DisplayIcon" "$INSTDIR\SiteParaZIM.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "DisplayVersion" "1.2.1"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "NoRepair" 1
SectionEnd
Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\ZimPLAY.lnk"
  Delete "$SMPROGRAMS\ZimPLAY\ZimPLAY.lnk"
  RMDir "$SMPROGRAMS\ZimPLAY"
  Delete "$INSTDIR\SiteParaZIM.exe"
  Delete "$INSTDIR\motor.py"
  Delete "$INSTDIR\LEIA-ME.txt"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\AVISOS-TERCEIROS.txt"
  Delete "$INSTDIR\NSIS-COPYRIGHT.txt"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico"
SectionEnd
