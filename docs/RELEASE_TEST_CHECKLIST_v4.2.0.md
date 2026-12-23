# Sightware v4.2.0 Windows release test checklist

**Build under test:** Windows onedir artifact from the successful workflow run linked from [PR #2](https://github.com/ayoItzzseb/Sightware/pull/2)
**Release draft:** `v4.2.0` (draft only; do not publish until the release gates below pass)
**Tester:** ____________________  **Date:** ____________________
**Windows version/build:** ____________________
**GPU and driver:** ____________________
**Displays and connection layout:** ____________________

## Prepare a safe test environment

- [ ] Download the artifact named `sightware-v4.2.0-windows-onedir` from the successful Windows smoke run. Extract the full artifact and keep `Sightware.exe` beside its `_internal` directory.
- [ ] Verify the artifact came from PR #2 at the commit shown by the workflow run. Do not use a build from an older run.
- [ ] Test from a separate folder. The packaged app stores its `data` and `logs` folders beside the executable. Back up any existing Sightware data before testing with it.
- [ ] Close other display-tuning tools before testing Sightware controls. Record the original display modes, NVIDIA Digital Vibrance values, saturation state, and warmth state.
- [ ] Use a second monitor or a safe recovery path for display-mode tests. Keep the first mode test to a known-good resolution and refresh rate.
- [ ] Do not edit, delete, or corrupt production files to test recovery. The automated regression suite already exercises future-schema preservation, corrupt metadata quarantine, archive limits, PNG validation, and updater path checks in temporary directories.

## Test the packaged build and basic use

- [ ] Launch `Sightware.exe` as a standard user. Confirm it opens without a console window, startup error, or missing-resource warning.
- [ ] Confirm the displayed application version is `4.2.0` and the Crosshair Gallery loads entries.
- [ ] Open the main tabs and dialogs. Confirm there are no blank pages, layout breakage, or recurring error popups.
- [ ] Restart the app. Confirm local settings and test data persist in the packaged app’s `data` folder.
- [ ] Confirm logs are written under the packaged app’s `logs` folder and that the app remains usable if network or game-client services are unavailable.
- [ ] Confirm the packaged-build updater message directs the user to download a release rather than attempting an unsupported in-app update.

## Test the crosshair overlay

- [ ] Enable the overlay on the primary display. Confirm it appears in the expected position and does not steal focus.
- [ ] Click and type through the crosshair area into another application or game window. Confirm the overlay does not intercept input.
- [ ] Move the game or target window between monitors. Confirm the overlay tracks its configured target and does not leave stale windows behind.
- [ ] If a monitor is positioned left of or above the primary monitor, test the overlay there. Confirm signed negative screen coordinates place it correctly.
- [ ] Test each supported crosshair style, including an arc, and confirm the preview matches the overlay closely enough to use.
- [ ] Toggle the overlay off and on, change its target display, and exit the app. Confirm all overlay windows close and no process is left running.
- [ ] If hotkeys are enabled, test activation and deactivation while another application has focus. Confirm no keystrokes are swallowed.

## Test display changes and recovery

- [ ] Change one display to a known-supported mode. Confirm Windows applies it and the 15-second confirmation countdown is visible.
- [ ] Let the countdown expire. Confirm the original mode on the same display is restored.
- [ ] Repeat the test and choose **Keep**. Confirm the new mode remains active and no later timer reverts it.
- [ ] Start a pending mode change, then switch the selected monitor. Confirm the pending change is reverted on its original monitor before the new selection takes effect.
- [ ] Apply a saved profile that targets a different connected monitor. Confirm the mode change is applied to that monitor and the countdown can restore its previous mode.
- [ ] Test an unavailable or unsupported profile target if one is available. Confirm the app reports the issue without changing another monitor’s mode.
- [ ] Change modes on two displays, then use **Restore all** and exit the app. Confirm each modified display returns to its original mode.
- [ ] Repeat a pending mode change and close the app before confirming. Confirm the app attempts to restore the original mode during shutdown.

## Test NVIDIA and color controls

- [ ] On an NVIDIA system, note the original Digital Vibrance value. Change it through Sightware and confirm the driver reflects the selected value.
- [ ] With Sightware owning a changed value, change Digital Vibrance externally in NVIDIA Control Panel. Ask Sightware to restore. Confirm it reports the external change and leaves that value untouched.
- [ ] Restore the value from Sightware when no external change occurred. Confirm it returns to the captured original value.
- [ ] Test profile application with a valid vibrance setting. Confirm it applies to the profile’s selected display and does not claim success if Windows or the driver rejects it.
- [ ] If saturation and warmth controls are available, adjust each and restore. Confirm the original color effect returns after restore and on app exit.
- [ ] If another Windows color effect is already active, confirm Sightware leaves it untouched and disables conflicting controls.

## Test network, refresh, and error handling

- [ ] Open Performance, trigger a refresh, then switch accounts or tabs before the response returns. Confirm an older response does not overwrite the current account’s view.
- [ ] Test with the game client closed and with network access temporarily unavailable. Confirm the app shows a useful idle/error state and remains responsive.
- [ ] Confirm repeated failures do not create a rapid request loop. Restore connectivity and verify a later retry can load data and artwork.
- [ ] If using live data, verify the account and match views populate correctly. Do not include Riot credentials, tokens, or private account identifiers in screenshots or bug reports.

## Record results

For each check, mark **Pass**, **Fail**, or **Not tested**. Add the exact app version, monitor, mode, and GPU details for any failure. Attach screenshots or logs only after removing account identifiers and secrets.

| Area | Result | Notes or evidence |
|---|---|---|
| Packaged launch and version |  |  |
| Gallery and local persistence |  |  |
| Overlay position and click-through |  |  |
| Mode countdown and automatic revert |  |  |
| Keep, monitor switching, and profile target |  |  |
| Restore all and shutdown recovery |  |  |
| NVIDIA external-change ownership |  |  |
| Saturation/warmth restore |  |  |
| Performance stale-response handling |  |  |
| Offline behavior and recovery |  |  |

### Report a failure

- **Check ID and severity:**
- **Steps to reproduce:**
- **Expected result:**
- **Actual result:**
- **Sightware version and commit:**
- **Windows build, display layout, GPU, and driver:**
- **Relevant sanitized logs or screenshots:**

## Release decision

Do not publish the draft if any of these checks fail: packaged launch, user-data preservation, crosshair click-through/positioning, display-mode recovery, restore-all behavior, external NVIDIA change preservation, or clean shutdown. Record all remaining failures in PR #2 and resolve them before publishing. The Windows CI run validates compilation, automated regressions, packaging, and bundled resources; it does not replace these desktop and hardware checks.
