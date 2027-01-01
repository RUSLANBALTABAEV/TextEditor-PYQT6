Unicode true
RequestExecutionLevel user
ManifestDPIAware true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"

!ifndef APPVERSION
  !error "APPVERSION is required"
!endif
!ifndef VERSION4
  !error "VERSION4 is required"
!endif

!define PRODUCT "TextEditor"
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\TextEditorPyQt"
!define LOCATION "$LOCALAPPDATA\Programs\TextEditor"
!define LINK "$SMPROGRAMS\TextEditor.lnk"
!define DESK "$DESKTOP\TextEditor.lnk"
Name "${PRODUCT} ${APPVERSION}"
OutFile "TextEditor-${APPVERSION}-x64-Setup.exe"
InstallDir "${LOCATION}"
SetCompressor zlib
SetCompress off
AllowSkipFiles off
ShowInstDetails show
ShowUninstDetails show
VIProductVersion "${VERSION4}"
VIAddVersionKey /LANG=1049 "ProductName" "${PRODUCT}"
VIAddVersionKey /LANG=1049 "ProductVersion" "${APPVERSION}"
VIAddVersionKey /LANG=1049 "FileDescription" "Установка ${PRODUCT} ${APPVERSION}"
VIAddVersionKey /LANG=1049 "FileVersion" "${VERSION4}"
VIAddVersionKey /LANG=1049 "LegalCopyright" "Copyright (c) 2024 Text Editor"

!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Установка ${PRODUCT} ${APPVERSION}"
!define MUI_WELCOMEPAGE_TEXT "Мастер установит редактор для вашей учётной записи Windows.$\r$\n$\r$\nПапка установки$\r$\n$INSTDIR$\r$\n$\r$\nПеред обновлением сохраните документы и закройте редактор."
!define MUI_FINISHPAGE_RUN "$INSTDIR\TextEditor.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Открыть TextEditor"
!define MUI_FINISHPAGE_RUN_NOTCHECKED
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE.txt"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "Russian"

Function .onInit
  SetShellVarContext current
  StrCpy $INSTDIR "${LOCATION}"
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "Нужна 64-разрядная версия Windows."
    Abort
  ${EndIf}
  ReadRegStr $0 HKCU "${APPKEY}" "InstallLocation"
  ${If} $0 != $INSTDIR
    IfFileExists "$INSTDIR\*.*" 0 +3
      MessageBox MB_OK|MB_ICONSTOP "Папка $INSTDIR уже занята. Сохраните её содержимое и освободите путь."
      Abort
  ${EndIf}
FunctionEnd

Section "Редактор и ярлык в меню «Пуск»" Core
  SectionIn RO
  SetOutPath "$INSTDIR"
  SetOverwrite on
  File "TextEditor.exe"
  File "LICENSE.txt"
  File "NOTICE.txt"
  ClearErrors
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  IfErrors setupFailed
  WriteRegStr HKCU "${APPKEY}" "DisplayName" "TextEditor"
  WriteRegStr HKCU "${APPKEY}" "DisplayVersion" "${APPVERSION}"
  WriteRegStr HKCU "${APPKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${APPKEY}" "DisplayIcon" '"$INSTDIR\TextEditor.exe",0'
  WriteRegStr HKCU "${APPKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${APPKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${APPKEY}" "NoRepair" 1
  IfErrors setupFailed
  IfFileExists "${LINK}" done
  CreateShortcut "${LINK}" "$INSTDIR\TextEditor.exe"
  IfErrors setupFailed
  WriteRegDWORD HKCU "${APPKEY}" "CreatedStartLink" 1
  Goto done
setupFailed:
  MessageBox MB_OK|MB_ICONSTOP "Мастер не смог завершить установку. Проверьте доступ к папке и повторите попытку."
  Abort
done:
SectionEnd

Section /o "Ярлык на рабочем столе" Desktop
  IfFileExists "${DESK}" done
  CreateShortcut "${DESK}" "$INSTDIR\TextEditor.exe"
  IfErrors done
  WriteRegDWORD HKCU "${APPKEY}" "CreatedDesktopLink" 1
done:
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${Core} "Установка редактора, лицензии и программы удаления для текущего пользователя."
  !insertmacro MUI_DESCRIPTION_TEXT ${Desktop} "Создать ярлык на рабочем столе, если такого ярлыка ещё нет."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Function un.onInit
  SetShellVarContext current
  ReadRegStr $0 HKCU "${APPKEY}" "InstallLocation"
  ${If} $0 != "${LOCATION}"
  ${OrIf} $0 != $INSTDIR
    MessageBox MB_OK|MB_ICONSTOP "Путь установки не совпадает. Удаление отменено."
    Abort
  ${EndIf}
FunctionEnd

Section "Uninstall"
retry:
  ClearErrors
  Delete "$INSTDIR\TextEditor.exe"
  IfErrors 0 removeLinks
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Закройте редактор и повторите удаление." IDRETRY retry
  Abort
removeLinks:
  StrCpy $0 0
  ReadRegDWORD $0 HKCU "${APPKEY}" "CreatedDesktopLink"
  ${If} $0 == 1
    Delete "${DESK}"
  ${EndIf}
  StrCpy $0 0
  ReadRegDWORD $0 HKCU "${APPKEY}" "CreatedStartLink"
  ${If} $0 == 1
    Delete "${LINK}"
  ${EndIf}
  Delete "$INSTDIR\LICENSE.txt"
  Delete "$INSTDIR\NOTICE.txt"
  Delete "$INSTDIR\Uninstall.exe"
  DeleteRegKey HKCU "${APPKEY}"
  SetOutPath "$TEMP"
  RMDir "$INSTDIR"
SectionEnd
