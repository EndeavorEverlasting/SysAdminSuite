# Capture a Windows dock incident

Use this path for a Lenovo dock LED turning off, alternating monitors, USB or Ethernet interruptions, a Windows **USB device not recognized** notification, an apparent driver reset/reconfiguration, or possible Bluetooth fallout during the same incident. Start on the affected Windows host in the signed-in user's session. Keep a working input path independent of the dock if available.

For a past incident or a request for native verification, assign the [local Windows investigation handoff](../handoff/dock-incident-windows-live-certification.md). It specifies the evidence the agent must collect and return.

## Capture before recovery

Open `Capture-DockIncident.cmd` from the canonical SysAdminSuite development checkout on the affected workstation. The launcher verifies the checkout against its origin default branch and keeps the current network posture. With no arguments it collects the 10 minutes before launch and takes a current device snapshot after the freshness check. Run once while the setup is working and retain the returned JSON path as a baseline. Run again immediately after a recurrence, before disconnecting the dock, restarting Windows, applying firmware or restarting devices or services. Add `-BaselinePath "FULL_PATH_FROM_THE_FIRST_CAPTURE"` to compare the current captures from the same Windows installation.

For an earlier incident, provide both timestamps with an offset. The end time is exclusive. Include the complete end minute if the finish time was approximate.

```cmd
Capture-DockIncident.cmd -Start "2026-01-15T13:00:00-05:00" -End "2026-01-15T13:03:00-05:00" -Observation "Dock power-button LED went white to off as external monitors alternated. Ethernet still passed traffic. Bluetooth mouse function was not checked."
```

Record whether the incident was a Windows notification, an observed connection loss, a device enumeration failure, a driver-install notice, or only a vendor-software indication. A Lenovo-branded notification is not proof that Lenovo installed a driver. Correlate the requested minute with SetupAPI, PnP, Windows Update and available application events; retain individual source coverage. The collector also queries the optional Task Scheduler Operational channel for Lenovo/Vantage/System Update/dock task messages when available; a missing or disabled channel must remain a coverage gap, not a negative finding. Check Lenovo Vantage/Commercial Vantage update history or scheduled-task history read-only *only if present*, before proposing any change to automatic updates. Preserve the working mouse, Bluetooth services, driver packages and scheduled tasks until a separately approved remediation is justified.

Record which LED changed, how the dock connects to the PC, and which displays, USB devices, network, charging and Bluetooth input or audio actually worked. Keep unknowns explicit. Use `-DockType` for the type on the physical label and `-DockFirmwareVersion` for a verified model-specific version. These fields store operator-provided evidence. The launcher requires ordinary Internet access to verify the checkout and performs no automatic network switch. If the incident prevents Git access, note the time and preserve relevant Windows event logs locally before changing anything. The historical capture can be run when Git access returns. It writes to `%LOCALAPPDATA%\SysAdminSuite\Evidence\Dock`. Keep the JSON local and share only reviewed, sanitized findings.

## Read the receipt

The existing collector now attaches a read-only `Assessment` to each private `sas-dock-incident/v1` JSON receipt. Its `SignalKinds`, bounded source/event references, `Coverage`, and `NextReadOnlyGate` are deterministic hypotheses only. It always reports `CausalAttribution = UNRESOLVED` and `MutationAuthorized = false`; even a successful SetupAPI installation section cannot prove that a specific driver package was replaced. The Windows agent must independently correlate identity, bound INF, and live behavior before recommending a separately authorized intervention.


- `OperatorReport` records physical observations. Compare it against `Timeline`, the retained Windows events in the requested UTC interval. Compare the separately timestamped `Snapshot` for present devices, PnP parents, driver versions, Bluetooth services, and physical network adapters.
- An empty `Timeline` means no matching events were collected. Inspect `EventSources` for disabled, unavailable, failed or truncated logs and their retention metadata. A disabled channel is listed without querying its retained events. Task Scheduler evidence is message-filtered for relevant updater names; timestamp correlation alone does not prove the task performed the observed driver change. SetupAPI records install/configuration activity and can miss a disconnect or a firmware change. SetupAPI timestamps are interpreted using the host's current time-zone rules. An ambiguous daylight-saving hour is marked rather than guessed.
- Look for a Display 4101 reset or graphics events, correlated USB/PnP removal and arrival of dock children, Windows Update or SetupAPI installation activity, and Bluetooth radio/service events. A baseline difference identifies a state change between two snapshots. The event ordering and common PnP parent are stronger evidence of a shared path than a nearby timestamp alone. A USB radio can be internal to the PC. Monitor inventory can include phantom EDID entries, so corroborate with actual screen behavior.
- Treat LED meaning and firmware application as open until the exact dock type, its connection mode and Lenovo's model documentation or updater evidence are known. A healthy current snapshot cannot establish what happened during an earlier reset.

`CAPTURED` (exit 0) means the required reads completed. `CAPTURE_PARTIAL` (exit 2) preserves available evidence with individual source states. `CAPTURE_FAILED` (exit 1) means no usable incident receipt was written.

## If Bluetooth input drops

Use the [Bluetooth recovery guide](BLUETOOTH-PERIPHERAL-RECOVERY.md) for the existing profile and Inspect flows. Capture paired devices while they work. After the next event, preserve the dock receipt, run Inspect in the affected session, and choose only the existing recovery action justified by the exact endpoint, radio or service evidence. A paired, sleeping spare and a stopped Manual per-user service are insufficient evidence of failure. Test pointer movement and clicks or audio on the intended device before closing the incident. Keep a pre-repair receipt and take a second snapshot if a repair is performed.

The capture does not reset devices, start or stop services, install firmware, schedule repairs or change network posture. Use Lenovo documentation for the identified dock type before considering a separately authorized firmware change.

## Reproducing a flash across dock and directly attached displays

In an operator-confirmed Windows incident with a ThinkPad Hybrid USB-C with USB-A Dock, Kernel-PnP event 1010 reported the SuperSpeed hub missing from the bus and counted nine devices removed. The hub returned roughly three seconds later. The Lenovo monitor's PnP parent chain ran through DisplayLink and that hub. The other monitor was attached directly to the Radeon GPU.

A controlled restart of the identified hub reproduced the same visible flash on both screens. Both DisplayLink interfaces and the dock-connected monitor acquired new arrival times. The directly attached monitor retained its earlier arrival time. An AMD power-policy event occurred during both recoveries, so that event alone is insufficient evidence of a GPU reset. The commanded restart reproduced the visual symptom without logging the spontaneous hub surprise-removal signature.

After recovery, the operator observed that the dock's white indicator remained dark while Windows reported both displays active. USB audio and Ethernet enumerated with problem code zero. Their end-to-end functions were untested. Record the physical indicator and functional checks separately, and match any later event 1010 to its device before counting another dock loss.

This case establishes that interruption of the dock hub can produce the reported flash. The initiating cause remains open among dock power, the upstream connection, and an internal reset. Windows exposed hub revision `5603`. Lenovo documents multiple component combinations for this model, so identifying the installed firmware bundle requires a model-specific version check. [Lenovo firmware component history](https://download.lenovo.com/pccbbs/mobiles/fhybd1042_1.html)
