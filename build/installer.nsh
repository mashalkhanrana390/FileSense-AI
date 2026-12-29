; FileSense AI — Custom NSIS Installer Script
; Developed by Mashal Khan

!macro customInstall
  CreateDirectory "$APPDATA\FileSense AI"
  CreateDirectory "$APPDATA\FileSense AI\logs"
  CreateDirectory "$APPDATA\FileSense AI\reports"
!macroend

!macro customUnInstall
  ; Preserve user data/logs in %APPDATA%\FileSense AI unless removed manually
!macroend
