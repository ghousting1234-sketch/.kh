# Phase 58 — Mini Chat Capture Privacy

## Contract
When ScreenShareService marks jarvis_screen_share/active=true, the Mini Chat overlay (expanded panel or minimized bubble) must request Android secure-window treatment by setting WindowManager.LayoutParams.FLAG_SECURE. When the preference becomes false, the flag must be removed.

## Lifecycle
- OverlayService registers a SharedPreferences.OnSharedPreferenceChangeListener for the screen-share active key.
- New overlay windows calculate their initial flags from the current capture state before addView.
- Existing windows update their LayoutParams on the main thread.
- removeOverlay clears the retained LayoutParams; service destruction unregisters the listener.

## Privacy boundaries
This protects only the JARVIS overlay window. It does not grant access to other apps, change MediaProjection consent, or enable remote vision. Phase 57's explicit allow_remote_screen_vision consent remains required for remote frame processing.

## Platform caveat
Android's secure-window contract prevents protected window content from appearing in screenshots and screen captures. Device/vendor implementations can render the protected region as black rather than exposing the underlying app. Therefore the implementation cannot claim that the background pixels are always revealed.

## Acceptance matrix
1. Expanded Mini Chat over a non-sensitive test screen: capture contains no Mini Chat text.
2. Minimized bubble: capture contains no bubble branding.
3. Underlay remains visible; if blacked out, record as a platform limitation and do not claim transparent exclusion.
4. Stop sharing: FLAG_SECURE is removed.
5. Start sharing while overlay is already visible: flag is applied without recreating the panel.
6. Start overlay after sharing has begun: flag is present before addView.
7. Rotate display and reopen panel/bubble: privacy state remains synchronized.
8. Revoke MediaProjection: capture stops and overlay protection is removed.
