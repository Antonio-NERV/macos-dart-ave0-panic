# macOS 27.3.1 kernel panic during a dart-ave0 write

**English** · [简体中文](README.zh-CN.md) · [Structured observations](incident.json) · [Offline comparison](compare.py) · [MIT](LICENSE)

An M5 Pro Mac running macOS 27.3.1 (26C91) restarted after the memory translation unit for Apple's video encoder reported an invalid mapping on a write. The last observed H.264 session ended **4 minutes 18 seconds before the panic**. The available records identify the fault path but leave the trigger unresolved.

One incident was observed. No controlled reproduction, hardware diagnosis or verified fix is available.

## What failed

The following fields are normalized for searching. Addresses and identifiers have been removed.

```text
dart-ave0
DART(CPUDART) error: SID 0 PTE invalid exception on write
AppleT8110DART.cpp:2407
Panicked task: kernel_task
Kernel extension in backtrace: com.apple.driver.AppleT8110DART
```

DART translates device memory addresses. The device attempted a write for which the translation table had no valid page entry. The local I/O registry associated `dart-ave0` with `ave0` and the `AppleAVE2` hardware video encoder. The snapshot showed no memory pressure, and both compressor and swap status were OK. These indicators cannot rule out a hardware fault.

## Before and after the restart

The Mac had moved from 27.2.1 to 27.3.1 about five days earlier. The table uses the panic's embedded wall time as zero. Report creation happened later. Times are rounded to the nearest second.

| Relative time | Observed event | Evidence |
|---|---|---|
| −4:45 to −4:33 | iCloud Photos service `cloudphotod` logged resource download requests. | Unified log |
| −4:19 | `mediaanalysisd` created an AVC compression session. `VTEncoderXPCService` started an AVC session within milliseconds. | Unified log |
| −4:18 | The client reported 335 frames encoded and zero dropped as it invalidated the compression session. Photos analysis properties were published for four assets shortly afterwards. | Unified log |
| At capture | The encoder service was waiting inside a release call into AppleAVE2. | Panic thread snapshot |
| 0:00 | DART reported an invalid write mapping. The kernel panicked. | Panic report |
| +0:20 | The next boot began. The Mac subsequently displayed a restart notice. | Boot time and system dialog |

Thread scheduling fields cannot establish the exact time of the last frame or the duration of the wait. No identifier ties a particular download to the completed encoding session or the failed write. Logs may omit activity.

## Seven slow encoder teardowns before the panic

The encoder service logged seven consecutive `AVE_Plugin_AVC_Finalize Exit` warnings in one burst about four and a half minutes before the panic. More than 99.9% of the elapsed time in each call fell inside `AVE_Session_AVC_Destroy`.

| Same-day comparison | Matched calls | Median Finalize | Longest Finalize | Next StartSession returned before prior Destroy |
|---|---:|---:|---:|---:|
| Warning burst | 7 | 272 ms | 2,864 ms | 7 of 7 |
| Other calls | 107 | 5.0 ms | 14.5 ms | 0 of 107 |

For each warning, the next session's start call returned **18–29 ms before** the previous teardown returned. In the other observations the order was reversed. Restricting the comparison to adjacent session numbers within 45 seconds in the same process left 7 of 7 versus 0 of 89.

**How the timing was measured.** Of 117 client-side session completions associated with background media analysis, 114 could be paired with complete Finalize and Destroy spans and a subsequent StartSession return. Entry and exit records were matched within each process by thread and object using the encoder's internal clock. Three incomplete observations were excluded, including the last two before the panic and one in a later batch without a panic. Missing records alone cannot establish a hang.

**What connects this to the snapshot?** The thread that logged the longest warning was also in the following call path in the panic snapshot. It belonged to the encoder service connected to `mediaanalysisd`. A different kernel thread reported the DART fault.

```text
vtsbe_Finalize → _CFRelease → FigBaseObjectFinalize
  → AppleVideoEncoder → IOConnectCallStructMethod → AppleAVE2
```

**What remains open?** The last observed client completion preceded the panic by about 258 seconds, and the final 12 seconds of unified logs were incomplete. A thread can serve many sessions. The data cannot tie the invalid write to a particular session or establish that overlap caused the fault. All seven warnings came from one burst in a single incident. A useful comparison would be whether the same ordering occurs on unaffected systems with AppleAVE2 913.71.1.

## How the evidence was checked

- The panic backtrace identified the Apple DART driver. A separate encoder service thread had AppleAVE2 kernel frames and AppleVideoEncoder user frames, matched locally by binary image IDs. This thread and the panicking thread are distinct.
- The encoder service and `mediaanalysisd` shared an OS process accounting group. The system log also recorded video thumbnail analysis. Together these observations support investigating background media work.
- The last observed session was paired by its local session identifier across creation and finalization. The time gap weakens the case for attributing the panic directly to that session.
- Only one matching report was available in retained diagnostics. The analysis used read-only inspection. No media file, app or specific OS regression was isolated.

## What to do with a similar report

Keep backups and record the core signature if the problem recurs. Follow [Apple's restart troubleshooting steps](https://support.apple.com/en-us/102382) and consider [Apple Diagnostics](https://support.apple.com/en-us/102550) if crashes repeat. No settings were changed as part of this investigation.

**iCloud Photos remains an untested hypothesis.** [Photos analyzes media on the device](https://www.apple.com/legal/privacy/data/en/photos/). [Pausing uploads](https://support.apple.com/en-us/108782) does not establish that downloads or local analysis have stopped. If the fault repeats around sync activity, a temporary [single-Mac sync change](https://support.apple.com/en-us/102179) could help compare conditions after originals are backed up. Avoid account-wide deletion. A quiet interval alone cannot establish a fix.

## Is it specific to this release?

[Apple's release record](https://developer.apple.com/news/releases/release-20261221i) confirms the build. The [public update notes](https://support.apple.com/en-us/127257) do not identify this panic. Two earlier first-person reports show related symptoms.

| Report | Similarity | Difference |
|---|---|---|
| [M4 Pro Mac mini, hardware transcoding](https://note.com/faiz_accele/n/ne9df433f6c12) | Same device label and invalid page entry | Read fault on build 24C101 |
| [M2 MacBook Air, repeated restarts](https://forum.parallels.com/threads/macbook-air-m2-crash.359425/) | Invalid page entry on write | Device label `dart-ave` on build 22A380 |

These anecdotes do not establish a shared cause, a failure rate or a regression in 27.3.1.

## Compare privately

From this directory, with Python 3.9 or later, substitute the path to your local report.

```sh
python3 compare.py < "/path/to/report.panic"
```

The script reads standard input and prints a fixed label. It accepts a JSON report with an optional JSON header or plain text starting with the panic line. Exit 0 means the same device, DART fault type, stream ID and write direction. Exit 1 indicates a related or different fault. Exit 2 means the input was unrecognized. A match says nothing about the underlying cause.

**Please keep raw reports private.** For comparisons, share only the chip family, OS build, fixed comparison label and broad workload. The [data file](incident.json) is a summary of selected fields. It omits calendar times, time zone, personal paths, identifiers, addresses, filenames, screenshots, unrelated processes and media. The publisher's GitHub identity remains public.
