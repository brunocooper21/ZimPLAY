Unicode true
!include "MUI2.nsh"
!include "x64.nsh"
Name "Site para ZIM Público"
OutFile "Instalar Site para ZIM 1.2 x64.exe"
InstallDir "$LOCALAPPDATA\Programs\SiteParaZIMPublico"
RequestExecutionLevel user
SetCompressor /SOLID lzma
VIProductVersion "1.2.0.0"
VIAddVersionKey "ProductName" "Site para ZIM"
VIAddVersionKey "FileDescription" "Instalador do Site para ZIM"
VIAddVersionKey "FileVersion" "1.2"
VIAddVersionKey "LegalCopyright" "Distribuição de teste para uso autorizado"
AllowSkipFiles off
!define MUI_ICON "InternetOffline.ico"
!define MUI_UNICON "InternetOffline.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\SiteParaZIM.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Abrir Site para ZIM"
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
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Não foi possível preparar a atualização. Se o Site para ZIM estiver aberto, deixe a tarefa terminar e feche a janela. Depois clique em Repetir. Se já estiver fechado, cancele para verificar o acesso à pasta." IDRETRY check_again
  end_install:
    SetErrorLevel 1
    Abort
  free_to_install:
FunctionEnd

Section "Site para ZIM"
  SetShellVarContext current
  Call CheckPreviousInstallation
  SetOutPath "$INSTDIR"
  File "SiteParaZIM.exe"
  File "motor.py"
  File "LEIA-ME.txt"
  File "AVISOS-TERCEIROS.txt"
  File "NSIS-COPYRIGHT.txt"
  CreateDirectory "$SMPROGRAMS\Site para ZIM Público"
  CreateShortcut "$SMPROGRAMS\Site para ZIM Público\Site para ZIM Público.lnk" "$INSTDIR\SiteParaZIM.exe"
  CreateShortcut "$DESKTOP\Site para ZIM Público.lnk" "$INSTDIR\SiteParaZIM.exe"
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "DisplayName" "Site para ZIM Público"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "DisplayIcon" "$INSTDIR\SiteParaZIM.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "DisplayVersion" "1.2"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "UninstallString" '"$INSTDIR\Desinstalar.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico" "NoRepair" 1
SectionEnd
Section "Uninstall"
  SetShellVarContext current
  Delete "$DESKTOP\Site para ZIM Público.lnk"
  Delete "$SMPROGRAMS\Site para ZIM Público\Site para ZIM Público.lnk"
  RMDir "$SMPROGRAMS\Site para ZIM Público"
  Delete "$INSTDIR\SiteParaZIM.exe"
  Delete "$INSTDIR\motor.py"
  Delete "$INSTDIR\LEIA-ME.txt"
  Delete "$INSTDIR\AVISOS-TERCEIROS.txt"
  Delete "$INSTDIR\NSIS-COPYRIGHT.txt"
  Delete "$INSTDIR\Desinstalar.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\SiteParaZIMPublico"
SectionEnd
