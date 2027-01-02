Unicode true
RequestExecutionLevel user
ManifestDPIAware true
!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"
!include "Sections.nsh"
!include "FileFunc.nsh"

!define PRODUCT "TextEditor ${EDITION}"
!define APPKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\TextEditorPyQt"
!define FILEKEY "Software\Classes\TextEditorPyQt.Document"
!define SHELLKEY "Software\Classes\*\shell\TextEditorPyQt"
!define LINK "$SMPROGRAMS\TextEditor.lnk"
!define DESK "$DESKTOP\TextEditor.lnk"
Name "${PRODUCT} ${APPVERSION}"
OutFile "TextEditor-${APPVERSION}-x64-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\TextEditor"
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

Var Previous
!define MUI_ABORTWARNING
!define MUI_LANGDLL_ALLLANGUAGES
!define MUI_LANGDLL_WINDOWTITLE "TextEditor ${APPVERSION}"
!define MUI_LANGDLL_INFO "Язык установки  /  Language  /  Til"
!define MUI_FINISHPAGE_RUN "$INSTDIR\TextEditor.exe"
!define MUI_FINISHPAGE_RUN_NOTCHECKED
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "LICENSE.txt"
!insertmacro MUI_PAGE_COMPONENTS
!define MUI_PAGE_CUSTOMFUNCTION_PRE SelectDirectory
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE VerifyDirectory
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "Russian"
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Uzbek"

!macro Localize id ru en uz
  LangString ${id} ${LANG_RUSSIAN} "${ru}"
  LangString ${id} ${LANG_ENGLISH} "${en}"
  LangString ${id} ${LANG_UZBEK} "${uz}"
!macroend
!insertmacro Localize core "Редактор и ярлык в меню «Пуск»" "Editor and Start menu shortcut" "Muharrir va Boshlash menyusi yorlig‘i"
!insertmacro Localize desktop "Ярлык на рабочем столе" "Desktop shortcut" "Ish stolidagi yorliq"
!insertmacro Localize explorer "Интеграция с Проводником" "File Explorer integration" "Fayl menejeri bilan integratsiya"
!insertmacro Localize verb "Открыть в TextEditor" "Open in TextEditor" "TextEditor bilan ochish"
!insertmacro Localize helpCore "Установка для текущего пользователя." "Install for the current user." "Joriy foydalanuvchi uchun o‘rnatish."
!insertmacro Localize helpDesk "Создать ярлык на рабочем столе." "Add a shortcut on your desktop." "Ish stoliga yorliq qo‘shish."
!insertmacro Localize helpShell "Добавить команду в меню файлов и редактор в «Открыть с помощью». Приложения по умолчанию сохранятся." "Add a file menu command and Open with support. Keep existing defaults." "Fayl menyusi va Ochish ro‘yxatiga qo‘shish. Standart dasturlar o‘zgarmaydi."
!insertmacro Localize x64 "Требуется Windows x64." "Windows x64 required." "Windows x64 kerak."
!insertmacro Localize occupied "Выберите пустую папку." "Select an empty folder." "Bo‘sh jild tanlang."
!insertmacro Localize failed "Закройте редактор, проверьте права на папку и повторите установку." "Close TextEditor, check folder permissions and try again." "Muharrirni yoping, jild ruxsatlarini tekshiring va qayta urining."
!insertmacro Localize update "Обновить установленную копию в папке $INSTDIR?" "Update the existing installation in $INSTDIR?" "$INSTDIR ichida o‘rnatilgan nusxa yangilansinmi?"
!insertmacro Localize un.invalid "Путь установки не совпадает." "Installation path mismatch." "O‘rnatish yo‘li mos kelmadi."
!insertmacro Localize un.retry "Закройте редактор и повторите удаление." "Close TextEditor and retry." "Muharrirni yoping va qayta urining."

Function SelectDirectory
  ${If} $Previous != ""
    Abort
  ${EndIf}
FunctionEnd

Function VerifyDirectory
  ${If} $Previous == ""
    IfFileExists "$INSTDIR\*.*" 0 done
    MessageBox MB_OK|MB_ICONSTOP "$(occupied)" /SD IDOK
    Abort
  ${ElseIf} $Previous != $INSTDIR
    Abort
  ${EndIf}
done:
FunctionEnd

!macro Extensions mode
  !insertmacro Extension "${mode}" ".txt"
  !insertmacro Extension "${mode}" ".log"
  !insertmacro Extension "${mode}" ".md"
  !insertmacro Extension "${mode}" ".ini"
  !insertmacro Extension "${mode}" ".json"
!macroend
!macro Extension mode ext
  !if "${mode}" == "add"
    WriteRegStr HKCU "Software\Classes\${ext}\OpenWithProgids" "TextEditorPyQt.Document" ""
  !else
    DeleteRegValue HKCU "Software\Classes\${ext}\OpenWithProgids" "TextEditorPyQt.Document"
    DeleteRegKey /ifempty HKCU "Software\Classes\${ext}\OpenWithProgids"
    DeleteRegKey /ifempty HKCU "Software\Classes\${ext}"
  !endif
!macroend

!macro RemoveShell
  ReadRegStr $0 HKCU "${SHELLKEY}\command" ""
  ${If} $0 == '"$INSTDIR\TextEditor.exe" "%1"'
    DeleteRegKey HKCU "${SHELLKEY}"
  ${EndIf}
  ReadRegStr $0 HKCU "${FILEKEY}\shell\open\command" ""
  ${If} $0 == '"$INSTDIR\TextEditor.exe" "%1"'
    !insertmacro Extensions "remove"
    DeleteRegKey HKCU "${FILEKEY}"
  ${EndIf}
!macroend

Section "$(core)" Core
  SectionIn RO
  Call VerifyDirectory
  ClearErrors
  SetOutPath "$INSTDIR"
  IfErrors setupFailed
  SetOverwrite on
  GetTempFileName $1 "$INSTDIR"
  IfErrors setupFailed
  File "/oname=$1" "TextEditor.exe"
  IfErrors copyFailed
  System::Call 'kernel32::MoveFileExW(w r1, w "$INSTDIR\TextEditor.exe", i 9) i.r2'
  StrCmp $2 "0" copyFailed
  File "LICENSE.txt"
  File "NOTICE.txt"
  File "COPYING"
  File "COPYING.LESSER"
  File "THIRD_PARTY.md"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  IfErrors setupFailed
  WriteRegStr HKCU "${APPKEY}" "DisplayName" "TextEditor"
  WriteRegStr HKCU "${APPKEY}" "DisplayVersion" "${APPVERSION}"
  WriteRegStr HKCU "${APPKEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${APPKEY}" "DisplayIcon" '"$INSTDIR\TextEditor.exe",0'
  WriteRegStr HKCU "${APPKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${APPKEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegStr HKCU "${APPKEY}" "Language" "$LANGUAGE"
  WriteRegDWORD HKCU "${APPKEY}" "NoModify" 1
  WriteRegDWORD HKCU "${APPKEY}" "NoRepair" 1
  IfErrors setupFailed
  IfFileExists "${LINK}" done
  CreateShortcut "${LINK}" "$INSTDIR\TextEditor.exe"
  IfErrors setupFailed
  WriteRegDWORD HKCU "${APPKEY}" "CreatedStartLink" 1
  Goto done
copyFailed:
  Delete "$1"
setupFailed:
  MessageBox MB_OK|MB_ICONSTOP "$(failed)" /SD IDOK
  Abort
done:
SectionEnd

Section /o "$(desktop)" Desktop
  IfFileExists "${DESK}" done
  CreateShortcut "${DESK}" "$INSTDIR\TextEditor.exe"
  IfErrors done
  WriteRegDWORD HKCU "${APPKEY}" "CreatedDesktopLink" 1
done:
SectionEnd

Section "$(explorer)" Explorer
  ClearErrors
  WriteRegStr HKCU "${SHELLKEY}" "" "$(verb)"
  WriteRegStr HKCU "${SHELLKEY}" "Icon" '"$INSTDIR\TextEditor.exe",0'
  WriteRegStr HKCU "${SHELLKEY}\command" "" '"$INSTDIR\TextEditor.exe" "%1"'
  WriteRegStr HKCU "${FILEKEY}" "" "TextEditor"
  WriteRegStr HKCU "${FILEKEY}" "FriendlyAppName" "TextEditor"
  WriteRegStr HKCU "${FILEKEY}\DefaultIcon" "" '"$INSTDIR\TextEditor.exe",0'
  WriteRegStr HKCU "${FILEKEY}\shell\open\command" "" '"$INSTDIR\TextEditor.exe" "%1"'
  !insertmacro Extensions "add"
  IfErrors 0 done
  MessageBox MB_OK|MB_ICONSTOP "$(failed)" /SD IDOK
  Abort
done:
SectionEnd

Section -Finish
  ${IfNot} ${SectionIsSelected} ${Explorer}
    !insertmacro RemoveShell
  ${EndIf}
  ${IfNot} ${SectionIsSelected} ${Desktop}
    ReadRegDWORD $0 HKCU "${APPKEY}" "CreatedDesktopLink"
    ${If} $0 == 1
      Delete "${DESK}"
      DeleteRegValue HKCU "${APPKEY}" "CreatedDesktopLink"
    ${EndIf}
  ${EndIf}
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${Core} "$(helpCore)"
  !insertmacro MUI_DESCRIPTION_TEXT ${Desktop} "$(helpDesk)"
  !insertmacro MUI_DESCRIPTION_TEXT ${Explorer} "$(helpShell)"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Function .onInit
  SetShellVarContext current
  !insertmacro MUI_LANGDLL_DISPLAY
  ${IfNot} ${RunningX64}
    MessageBox MB_OK|MB_ICONSTOP "$(x64)" /SD IDOK
    Abort
  ${EndIf}
  ReadRegStr $Previous HKCU "${APPKEY}" "InstallLocation"
  ${If} $Previous != ""
    StrCpy $INSTDIR $Previous
    MessageBox MB_YESNO|MB_ICONQUESTION "$(update)" /SD IDYES IDYES +2
    Abort
    ReadRegDWORD $0 HKCU "${APPKEY}" "CreatedDesktopLink"
    ${If} $0 == 1
      !insertmacro SelectSection ${Desktop}
    ${EndIf}
    ReadRegStr $0 HKCU "${SHELLKEY}\command" ""
    ${If} $0 == ""
      !insertmacro UnselectSection ${Explorer}
    ${EndIf}
  ${EndIf}
  ${GetParameters} $R0
  ClearErrors
  ${GetOptions} $R0 "/EXPLORER=" $R1
  ${IfNot} ${Errors}
    ${If} $R1 == "0"
      !insertmacro UnselectSection ${Explorer}
    ${ElseIf} $R1 == "1"
      !insertmacro SelectSection ${Explorer}
    ${EndIf}
  ${EndIf}
  ClearErrors
FunctionEnd

Function un.onInit
  SetShellVarContext current
  ReadRegStr $0 HKCU "${APPKEY}" "Language"
  ${If} $0 != ""
    StrCpy $LANGUAGE $0
  ${EndIf}
  ReadRegStr $0 HKCU "${APPKEY}" "InstallLocation"
  ${If} $0 != $INSTDIR
    MessageBox MB_OK|MB_ICONSTOP "$(un.invalid)" /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Section "Uninstall"
retry:
  ClearErrors
  Delete "$INSTDIR\TextEditor.exe"
  IfErrors 0 removeLinks
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(un.retry)" /SD IDCANCEL IDRETRY retry
  Abort
removeLinks:
  !insertmacro RemoveShell
  ReadRegDWORD $0 HKCU "${APPKEY}" "CreatedDesktopLink"
  ${If} $0 == 1
    Delete "${DESK}"
  ${EndIf}
  ReadRegDWORD $0 HKCU "${APPKEY}" "CreatedStartLink"
  ${If} $0 == 1
    Delete "${LINK}"
  ${EndIf}
  Delete "$INSTDIR\LICENSE.txt"
  Delete "$INSTDIR\NOTICE.txt"
  Delete "$INSTDIR\COPYING"
  Delete "$INSTDIR\COPYING.LESSER"
  Delete "$INSTDIR\THIRD_PARTY.md"
  Delete "$INSTDIR\Uninstall.exe"
  DeleteRegKey HKCU "${APPKEY}"
  System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, p 0, p 0)'
  SetOutPath "$TEMP"
  RMDir "$INSTDIR"
SectionEnd
