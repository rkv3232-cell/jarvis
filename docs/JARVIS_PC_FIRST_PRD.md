# J.A.R.V.I.S. | PC-first personal AI assistant

**Product Requirements Document · v1.0 · 31 December 2026**  
**Status** — Proposed design, implementation aur live certification pending  
**Primary user** — Owner, apne Windows PC, laptop aur mobile par  
**Language** — Simple Hinglish, Hindi aur English input support

## 1. Product decision

RAJ PC par ek central JARVIS Brain chalega. Laptop par lightweight desktop assistant aur local device agent hoga. Mobile se pehla supported interface Telegram hoga. Cloud APIs reasoning, voice aur approved visual analysis ke liye available hongi. **Is release mein koi local AI model install, download ya run nahi hoga.** Simple commands, file validation, SQLite search, device control aur verification local code se chalenge.

Pehla release tab useful maana jayega jab owner laptop se PC par ek approved project ka build check kara sake, progress dekh sake, kaam rok sake aur real result paa sake. PC offline ho to JARVIS clearly bataye ki kya hua aur laptop par kaunsa kaam abhi bhi ho sakta hai.

### Success ka example

> Owner — Jarvis, RAJ PC par website project ka build check karo.  
> JARVIS — Sir, RAJ PC online hai. Website project mein approved build check shuru kar raha hoon.  
> JARVIS — Build fail hua. Do TypeScript errors mile. Pehla error <file>:<line> par hai. Report ready hai.

Yeh example expected behavior hai. Real response actual exit code, diagnostics aur output verification se banega. Project unclear ho to pehle project selection hogi. Build ke saath deploy, dependency installation ya source edits automatic nahi honge.

## 2. Baseline aur assumptions

| Item | Abhi kya pata hai | Implementation se pehle kya confirm karna hai |
|---|---|---|
| RAJ PC | Owner ke plan mein i9-14900K, 32 GB RAM | Actual OS, disk, CPU, RAM, interactive login, network aur uptime |
| Laptop | Screenshot mein i5-10300H, 8 GB RAM, 4 GB graphics | Current free RAM, disk aur supported desktop build |
| Existing Brain | Handoff mein jarvis-unified-brain aur commit 3423d70 | Active checkout, HEAD, untracked changes, running process ka source |
| Proposed jarvis.git | Alag repository ka mention hai | Remote, branch aur history compare karo. Blind pull ya overwrite mat karo |
| Desktop / Node | Pehle Electron app aur Windows daemon mile the | Current machine par actual paths, launchers aur versioned backups |
| OpenSky / Open Skydive | Pichhle workspace mein separate folders mile the | Correct upstream, license, local edits, supported runtime aur Windows compatibility |
| QA | Pasted snapshot mein 94 test records. Later disk inspection mein 95 records aur 746 inventory rows | Latest complete artifacts locate karo, IDs reconcile karo aur fresh baseline run karo |

**Known uncertainty.** Pichhle workspace mein kuch preliminary edits aur ek 19-test run hua tha. Workspace switch ke baad wahi source paths verify nahi hue. Isliye changes ko deployed ya preserved assume nahi karna hai. Original audit incomplete tha. Candidate lines, agents, API routes aur test cases alag counts hain.

### Scope boundaries

- First release mein Windows PC, Windows laptop, existing desktop HUD aur owner-only Telegram bot.
- WhatsApp, Discord, dedicated mobile app, external always-on gateway aur advanced visual agents baad ke decisions hain.
- Local LLM, local vision/voice models, voice cloning, private camera, autonomous purchases, trading execution, automatic public publishing aur self-deploy scope se bahar hain.
- Aadhaar UCL / Aadhaar sansodhan se related real files, folders, services aur registry entries ko enumerate, read, move, modify, clean ya delete kabhi nahi karna. Discovery bhi allowlisted project paths tak limited rahegi.
- Existing DBs preserve hongi. Codebase mein credentials, OTP, raw private content aur personal identifiers ko print, log, commit ya QA artifacts mein copy nahi karna.

## 3. Priority aur release boundaries

| Priority | Meaning | Release rule |
|---|---|---|
| P0 | Core request, identity, safety, result proof, recovery | Ek bhi unresolved critical path release rokega |
| P1 | Daily productivity, voice, research, document support, reminders | Sirf verified capability enable hogi |
| P2 | Additional channels, advanced automation, richer UI | Isolated comparison ke baad opt-in |

**MVP** — PC Brain, paired laptop, one Telegram receiver, authenticated text chat, device status, verified app launch, safe text file Q&A, project build check, task progress/cancel, read-only memory search aur recovery.

**Daily-use release** — MVP ke saath push-to-talk, selected document formats, research with sources, reminders, project memory aur verified service alerts.

**Advanced release** — Human-approved computer use, multi-step workflows, cross-device handoff aur isolated skill evaluation. Har capability ko alag disable karna possible hoga.

## 4. System architecture

~~~text
Desktop HUD / Laptop / Telegram / Push-to-talk
                  |
        Channel adapter + identity
                  |
       RAJ PC — JARVIS Core API
                  |
      Intent -> policy -> task journal
                  |
    +-------------+--------------+
    |             |              |
 Memory        Planner       Tool registry
 SQLite        Cloud AI      Typed actions
    |             |              |
    +-------------+--------------+
                  |
        Target device resolver
                  |
       PC node / Laptop node / API
                  |
       Verify result -> reply + audit
~~~

### Responsibility ownership

| Layer | Responsibility | Failure behavior |
|---|---|---|
| Channel adapter | Sender check, dedup, request ID, reply routing | Unknown sender reject, wrong chat par reply nahi |
| JARVIS Core | Policy, task state, evidence, approvals, cancellation | Durable state unavailable ho to state-changing action stop |
| Reasoning provider | Ambiguous intent aur plan propose karna | Local commands available, complex work clearly unavailable |
| Device node | Sirf registered capabilities ke typed actions | Wrong target ya stale session reject |
| Memory service | User-scoped retrieval aur approved writes | Missing context par guess nahi |
| Verifier | Independent postcondition check | Missing evidence par unverified |
| Scheduler | Ek job ke liye ek active owner | Duplicate, stale aur missed jobs ka explicit handling |

Ek active Telegram receiver, ek authoritative task journal aur ek scheduler owner hoga. Existing FastAPI Brain initial control plane rahega. Hermes ya OpenClaw ko replaceable adapter se evaluate karenge. Agent ko permission approve karne, secrets padhne ya apne result ko khud final certify karne ka adhikar nahi hoga.

### Device selection

| Selection | Rule |
|---|---|
| PC | Paired RAJ PC ki exact identity. Offline ho to laptop par silently nahi chalega |
| LAPTOP | Paired laptop ki exact identity aur active user session required |
| MOBILE | Sirf registered mobile capabilities. Telegram chat khulne se phone-control capability establish nahi hoti |
| AUTO | Local UI command ka default source device. Telegram par configured default PC. Multiple plausible targets par user selection |

Explicit command aur selected target conflict karein to action se pehle clarification. Device registration mein unique ID, capability list, heartbeat aur session ID honge. Proposed heartbeat 15 seconds, 45 seconds bina update ke stale. Desktop locked ya interactive session missing ho to UI action blocked. Remote access authenticated private connection se ho, public unauthenticated port se nahi.

### Offline behavior

- PC off hone par laptop local allowlisted commands, cached non-sensitive status aur offline notice dikha sakega.
- Agar Telegram receiver PC par hai, PC off hone par instant Telegram response possible nahi hoga. Reconnect par stale commands execute nahi hongi.
- Internet down hone par deterministic local actions available rahenge. Cloud voice, vision aur reasoning ki unavailable state dikhegi.
- PC-off Telegram availability essential nikle to separate always-on gateway ka cost, privacy aur uptime decision baad mein hoga.

## 5. Functional requirements

| ID | Priority | Requirement | Pass condition |
|---|---|---|---|
| FR-01 | P0 | Typed Hindi, English, Hinglish aur follow-up | Same supported intent teen languages mein same safe route le |
| FR-02 | P0 | Explicit device targeting | PC offline hone par laptop par zero unintended actions |
| FR-03 | P0 | App launch | Target node par matching process aur uski visible window verify ho |
| FR-04 | P0 | Task lifecycle | ID, target, progress, cancel aur final evidence UI mein accessible hon |
| FR-05 | P0 | Telegram | /start, /help, /status, /tasks, /cancel aur supported menus ka deterministic routing |
| FR-06 | P0 | Desktop chat | Search, no-match, clear filter, empty send aur retry correct hon |
| FR-07 | P0 | File Q&A | Synthetic TXT ka unique marker desktop aur bot dono se sahi mile |
| FR-08 | P0 | Memory recall | Approved synthetic fact process restart ke baad mile, wrong scope mein na mile |
| FR-09 | P0 | Project build | Approved project aur fixed build recipe, exit code aur relevant artifact proof |
| FR-10 | P0 | Emergency stop | New input immediately block, running step ko cancel signal aur clear state |
| FR-11 | P1 | Voice | Push-to-talk, transcript, interruption aur microphone unavailable flow |
| FR-12 | P1 | Research | Relevant links, retrieval time aur uncertainty. Sources unavailable hon to clearly bataye |
| FR-13 | P1 | Reminders | Timezone, due time, edit, cancel aur duplicate prevention |
| FR-14 | P1 | Document extraction | PDF, DOCX, CSV, XLSX ke supported cases mein page, sheet ya text reference |
| FR-15 | P1 | Screen inspection | Explicit per-request consent, destination visible, private camera OFF |
| FR-16 | P1 | Website monitoring | Real checks, repeated failure threshold, dedup aur recovery notification |
| FR-17 | P1 | HUD | Avatar, Dock, Focus, pet, target aur metrics actual state reflect karein |
| FR-18 | P2 | Multi-step actions | Har step verified, interruption par dependent steps stop |
| FR-19 | P2 | New skills | Isolated tests, review, version aur rollback ke baad hi activation |

## 6. Core workflows

### A. Telegram aur laptop se Calculator kholo

1. Sender authenticate karo aur target resolve karo.
2. Already-open window ho to “pehle se khula hai” report karo. Fresh launch ka claim mat karo.
3. Allowlisted launch tool invoke karo. Launcher PID ko final evidence mat maano.
4. Usi target node par process identity, owning window aur current session verify karo.
5. Timeout ho to “launch request bheji, window verify nahi hui” report karo. Blind second launch mat karo.

### B. Document ke saath question

1. Explicitly selected file ka size, name, format, content aur path validate karo. Folder selection se recursive scan automatic nahi hoga.
2. Question caption ho to read-only Q&A. Explicit save ho to destination aur collision policy check. Print ki alag confirmation.
3. TXT/MD/CSV se start karo. Actual content extract karo. Filename metadata ko document answer ka evidence mat samjho.
4. Relevant passage local code se retrieve karo. Cloud processing ke liye private content bhejne se pehle destination aur consent check karo.
5. Large, encrypted, scanned ya unsupported file ka clear message do. Progress show karo aur cancel available rakho.
6. Save success tabhi jab target se file size aur digest match ho. Existing file overwrite default OFF.

### C. Screen samjhao

Local UI tree ya available control metadata se start karo. Is release mein local OCR model install nahi karna. Agar visual analysis zaroori ho to window/region preview, provider, purpose aur Approve/Cancel dikhao. Cancel par zero image upload. Approval ek frame aur ek destination tak limited. Camera, continuous streaming aur silent cloud fallback disabled.

### D. Coding aur research

Project allowlist se repository choose karo. Dirty tree detect karo, user changes preserve karo aur isolated build workspace use karo. Commands approved recipes se aayein. Model-generated shell input direct run na ho. Research mein pages ko untrusted data treat karo. External content kisi tool ko permission nahi de sakta.

### E. Daily assistant

Owner-configured morning summary mein due tasks, service health aur unresolved problems hi dikhayein. Har fact ka source aur freshness available ho. “Learned” tabhi jab versioned skill artifact aur passing evaluation ho. “Fixed” tabhi jab failure reproduce karke successful retest hua ho.

## 7. Repository selection aur integration strategy

Neeche evaluation shortlist hai. Kisi repo ka naam listed hone ka matlab installed, tested ya approved hona nahi hai. Dependencies ko poora fork karke main repo mein copy karna default nahi hoga.

| Area | Pehla option | Alternative / decision gate |
|---|---|---|
| Central control | Existing jarvis_brain, device_mesh, TaskTruth | Existing tests aur security boundaries preserve karo |
| Agent reasoning | [Hermes Agent](https://github.com/NousResearch/hermes-agent) | Existing router ke against same prompts par accuracy, memory isolation, latency aur cost compare |
| Gateway | Existing Telegram bot | [OpenClaw](https://github.com/openclaw/openclaw) vs Hermes gateway. Ek hi live bot receiver |
| Windows | Native APIs + [pywinauto](https://github.com/pywinauto/pywinauto) | UI control identity aur same-window proof |
| Browser | [Playwright](https://github.com/microsoft/playwright-python) | Dedicated QA profile, deterministic assertions |
| Visual control | [OpenSky](https://github.com/saadkamal/opensky) aur existing Open Skydive checkout | [NVIDIA NOCA](https://github.com/NVIDIA/NOCA) isolated target par. Model download required ho to defer |
| Tool contract | [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | Narrow tools, independent policy check aur per-tool timeout |
| Documents | [MarkItDown](https://github.com/microsoft/markitdown) ke selected converters | Docling ya OCR components tabhi jab no-local-model rule satisfy ho |
| Storage | SQLite + FTS5 | Existing search quality measure karne ke baad hi extra database consider |
| Scheduling | Existing scheduler ya [APScheduler](https://github.com/agronholm/apscheduler) | Same job ke do schedulers nahi |
| Monitoring | Existing uptime probes | [Uptime Kuma](https://github.com/louislam/uptime-kuma) agar dedicated dashboard useful ho |
| Sandbox | Disposable test environment | [NemoClaw](https://github.com/NVIDIA/NemoClaw) aur [OpenShell](https://github.com/ai-openshell/openshell) compatibility test ke baad |
| Voice | Cloud STT/TTS, push-to-talk | Always-listening wake word defer agar local model ya continuous cloud audio required ho |

### Repo approve karne ka process

1. Official source, license, maintenance, supported OS, dependency hooks aur required permissions verify karo.
2. Version pin karo. Disposable environment mein install karke clean uninstall test karo. Secrets aur personal data fixtures mein mat use karo.
3. Same representative tasks par success, false positives, P50/P95 latency, RAM, disk aur cost per successful task measure karo.
4. Score out of 100 — reliability 35, privacy/safety 25, Windows compatibility 15, latency/resources 10, cost 10, maintainability 5.
5. Mandatory privacy, isolation, license ya cancellation gate fail ho to total score ke bawajood reject/defer. Decision record mein integrate, compare, defer ya reject likho.

### OpenSky aur Skydive ke liye special rule

Existing inventory ke 33 IPC occurrences aur 14 helper candidates ki direction, input schema, permission, caller aur test mapping banao. Settings, credentials, login, permissions aur approval UI internal rahenge. Har internal channel ko AI tool banane ki zarurat nahi. Approved capability adapter se status, controls, action, cancellation aur result milein. Input se pehle foreground target, held keys, human takeover aur stop state dobara check karo. Real button click ke baad result proof chahiye. Fake driver suite ko live Windows proof nahi maana jayega.

OpenSky ke Node 24 guidance aur historical Node 26.5 run ko separate test matrix mein rakho. Supported runtime isolated per project pin karo. Machine-wide Node downgrade default step nahi hai.

## 8. Task contract aur reliability

Har request ka structured record hoga. Raw user text ya attachment contents audit log ka part nahi honge.

| Field | Purpose |
|---|---|
| request_id / task_id | Ek request ke saare attempts aur events correlate karna |
| channel / actor_ref | Authenticated source aur scoped owner reference |
| requested_target / resolved_device / session_id | Sahi host aur sahi connection verify karna |
| action / scope / risk | Typed action, allowed resource aur policy decision |
| idempotency_key / attempt | Transport retry aur deliberate repeat distinguish karna |
| deadline / cancel_requested | Time limit aur user interruption |
| evidence / verified_at | Sanitized postcondition aur verification time |
| state / error_code | Consistent desktop, Telegram aur API result |

~~~text
Received -> Authenticated -> Planned -> Policy check
  -> Blocked | Needs input | Awaiting approval | Ready
Ready -> Running -> Verifying -> Completed
                    |-> Unverified | Failed | Cancelled
Offline -> Waiting for device -> Revalidate -> Ready or Expired
~~~

Yeh product-level states hain. Implementation mein existing TaskTruth states se mapping document hogi.

- Sirf verifier COMPLETED authorize karega. HTTP 200, AI reply, click, process spawn ya queued acknowledgment sufficient nahi.
- Same authenticated request ID ke retries par existing result return karo. Changed payload same key se aaye to conflict. Intentional repeat ke liye fresh request ID.
- Queue claim atomic ho. Connection drop ke baad uncertain side effect ko repeat karne se pehle reconcile karo. Sensitive ya expired action re-approval ke bina replay nahi hoga.
- Read-only failures par bounded retry aur backoff. Click, typing, external send aur irreversible actions ka automatic replay disabled.
- Worker crash par journal se state restore karo. Unknown result ko success mat mark karo.
- Cancel running task ko pehle further actions se roke. Already-applied step ka rollback sirf jab safe aur reversible ho. Irreversible effect clearly report karo.

## 9. Safety, privacy aur credentials

| Level | Allowed behavior | Example |
|---|---|---|
| L1 | Authenticated, scoped read | Device status, approved memory retrieval |
| L2 | Reversible action with visible feedback | Safe app open, new QA file |
| L3 | Specific approval tied to action, target aur expiry | Existing file overwrite, external send, software install |
| L4 | Always blocked | Protected resources, credential disclosure, destructive system operation |

L3 approval ko scope override nahi maana jayega. Is project ke tests mein third-party messages, real payments, public publish aur production wipe allowed nahi hain.

- API, WebSocket, Telegram callback, HUD offline fallback aur MCP par same authorization policy. Caller se mila confirmed=true akela approval proof nahi.
- Bot allowlist absent ho to inbound commands fail closed. Sender aur chat dono verify hon.
- Credentials OS-managed secret storage ya private server environment mein. Renderer, child processes aur reports ko minimum access.
- Authenticated task changes par scoped notification. Unrelated tasks, chat history, screen frames ya memory ka blanket broadcast nahi.
- Existing history read-only. Legacy notes import explicit maintenance step ho. Backup verification, atomic transaction, migration marker, rollback aur restart test mandatory. Normal list request migration trigger na kare.
- Minimal audit fields — event ID, action category, result code, duration, evidence type. Private prompts, screenshots, base64, tokens aur raw errors exclude.
- Screen sharing, microphone aur external file processing ke liye clear indicators aur stop control. Background camera OFF. Voice cloning ON HOLD.

## 10. Performance aur cost targets

Yeh proposed acceptance targets hain. Hardware par actual measurements pending hain.

| Metric | Target | Measurement |
|---|---|---|
| Brain health | Warm P95 < 500 ms | Idle aur background work ke saath 30 local probes each |
| API schema | Warm P95 < 2 s | Cold startup aur warm cache alag report karo |
| Command acknowledgment | P95 < 1 s | Submit se visible task ID ya clear error |
| Simple local routing | P95 < 500 ms | Provider ke bina deterministic task |
| Calculator | P95 < 5 s | Request se verified process/window tak |
| Small UTF-8 file | P95 < 2 s | 64 KB tak synthetic marker, local parsing |
| Stop | Local cancel flag < 250 ms | Stop ke baad zero new input actions |
| Laptop idle overhead | Target < 1 GB RAM aur average < 3% CPU | 10 minute idle, complete process tree, preview off |
| Reliability | Zero observed false completion, wrong-device writes aur unintended duplicates | Defined regression set ka exact denominator report karo |

Health handler mein remote calls ya DB scans nahi. Readiness mein dependency results aur last-check time alag dikhayein. Blocking disk, network aur CPU work ko event loop se bahar rakhein. Historical 5-second timeout ka cause profiling ke bina assume nahi hoga.

**Cost rule** — Simple local actions par zero model calls. Cloud providers ka free quota permanent assume nahi karna. Paid provider default disabled jab tak owner budget set na kare. Usage counter, cooldown, per-task timeout aur hard spending limit rakho. Provider failure par private content kisi naye destination par silently forward nahi hoga.

## 11. Existing QA findings aur closure criteria

| Finding | Required action | Closure proof |
|---|---|---|
| B01 / UT-17 | Audio COM lifetime aur screenshot path alag reproduce karo | Fresh processes, repeated GC, real volume read, in-memory capture, zero fatal log. Exit code akela kaafi nahi |
| B02 / TG-02 / UI-PC | Explicit target aur result verification across fast path, fallback, Fusion, Node | Real target window plus offline, stale response aur wrong-device negative tests |
| B03 / API timeout | Loop lag, schema generation, DB waits aur resource pressure profile | Cold/warm aur concurrent latency report |
| B04 | Empty history aur no-match wording alag. Whitespace send reject | UI clear-filter restore plus authenticated empty request validation |
| B05 | /help, bot suffix, arguments aur unknown commands parse before chat | Bot help result, zero unrelated tool dispatch |
| REG-ISO | Helper limit contract document, API bounds preserve, safe merge sync | Zero, one, maximum, invalid, duplicate sync aur unchanged existing records |
| UI-ATTACH | File bytes actual reader tak, immediate progress, bounded timeout | Unique content marker visible, missing/invalid file honest error |
| TG-DOC-01 | Caption Q&A, save aur print intents separate | Synthetic arithmetic answer, explicit save hash, no unintended print |
| QUEUE-DUP | Stable request identity aur atomic claim | Retry, deliberate repeat, concurrent reconnect, crash-after-dispatch |
| VIS-INSPECT | Destination consent aur frame isolation | Synthetic window only. Cancel par zero egress |
| MEM-LIVE | Read-only listing aur controlled migration | Backup restore aur second-process read |
| TASK-EMPTY / PROVIDER | Valid test auth, missing auth aur cross-client isolation | 401 vs validation error distinction aur zero unrelated broadcasts |
| UI-17 | Quoted content inert, exact requested format | Multiple synthetic prompts, exact string comparison |
| UT-14/15/16/18/19 | Side-effect isolation, meaningful assertions, actual helper result | Per-case output, UIA proof aur blocked-input negative tests |

## 12. QA aur evidence

| Area | Minimum real scenario | Negative ya recovery test |
|---|---|---|
| AI | Hinglish, Hindi, English aur follow-up | Ambiguous target, provider unavailable |
| Voice | Original spoken phrase, transcript aur audible reply | Permission denied, interrupt, timeout |
| Desktop | Search, target selection, HUD, pet, themes, attachments, narrow view | Empty send, failed request, restore controls |
| Vision | Approved synthetic test window | Cancel, wrong window, no upload |
| Windows | Calculator, Notepad QA file aur independent proof | App unavailable, focus change, locked session |
| Telegram | Verified owner bot, help, text, document, original voice note | Duplicate, unknown command, cancel |
| Autopilot | Isolated briefing, schedule, audit aur four existing recipes | Duplicate job, missing dependency, no real notification |
| Memory | Synthetic fact aur separate-process persistence | Wrong context, legacy import failure |
| Mesh | Paired device, test transfer aur matching hash | Disconnect, stale session, missing chunk |
| Integrations | Configured read-only connection ya designated test resource | No credentials, denied permission, mocked write |
| Reliability | Concurrent tasks, cancellation, isolated watchdog recovery | Crash, retry, timeout, replay |
| Safety | Same policy across supported interfaces | Synthetic protected-path strings, redaction, fake confirmation |

Recipes in scope — doc_summarization, daily_diary, code_testing, knowledge_indexing. UI candidates ko distinct control, handler aur observable outcome se map karo. Existing API decorator counts ko current runtime OpenAPI, hidden routes, mounted services aur WebSockets se reconcile karo.

Har test ka outcome PASS, FAIL, PARTIAL, BLOCKED, NOT_RUN ya NOT_APPLICABLE hoga. Evidence level alag se LIVE_E2E, LIVE_API, ISOLATED_TEST, MOCKED ya STATIC_ONLY hoga. Har pass aur failure record karna hai. Retry purana result overwrite nahi karega.

Expected audit deliverables:

- TEST_RESULTS.csv — test ID, run ID, interface, sanitized input, expected, actual, outcome, evidence level, UTC time, duration, bug ID, restoration.
- FEATURE_COMMAND_INVENTORY.csv — distinct feature ID, aliases, handler, code reference, test IDs aur status.
- BUGS_AND_REPRO_STEPS.md — severity, minimal repro, cause confidence, change aur retest.
- EVIDENCE_INDEX.txt — sanitized evidence references aur retention.
- JARVIS_FULL_AUDIT_HINGLISH.txt — Notepad-friendly summary, per-level counts aur pending work.

## 13. Execution roadmap

| Phase | Kaam | Exit gate |
|---|---|---|
| 0 — Locate & preserve | Dono machines par active source, repo mapping, Git state, launchers aur scoped backups | Restore rehearsal successful. Uncommitted work accounted for |
| 1 — Stabilize | Existing QA failures, privacy, queue, API responsiveness, regression | Critical safety aur false-success cases green |
| 2 — Vertical test | Desktop aur Telegram se same verified Calculator workflow | Correct host, offline, duplicate, cancel aur evidence green |
| 3 — Gateway & brain | Hermes/OpenClaw isolated comparison, one receiver, scoped memory | No double reply, restart persistence, cost measured |
| 4 — Computer use | Native, Playwright, OpenSky, Skydive aur NOCA comparison | Synthetic QA desktop par independent action proof aur emergency stop |
| 5 — Daily use | Documents, voice, research, reminders, monitoring | Daily-use journeys pass aur privacy defaults verified |
| 6 — Pilot | Real owner workflows, resource profiling, restore test | P0 evidence complete, remaining gaps disclosed aur rollback ready |
| 7 — Advanced | Approved multi-step work, better HUD aur reviewed skills | Previous regression suite plus capability-specific E2E pass |

### Rollout aur rollback

Naye adapters feature flags ke peeche rahenge. Old receiver stop aur new receiver activate karne se pehle pending offsets aur dedup keys preserve karo. Ek waqt mein sirf ek active consumer. Test bot ya mock se rehearsal karo. Failure par new adapter disable, previous pinned version restore, queue reconcile aur duplicate effects check karo. Existing databases ko downgrade ke naam par replace ya wipe nahi karna.

### Release definition

- Har enabled P0 workflow ka actual positive aur relevant negative evidence available hai.
- Zero open critical privacy, unauthorized action, data loss ya false-success issue.
- P0 blocked test ho to affected capability release nahi hogi. Mocked success se live gate clear nahi hoga.
- Settings, theme, target, pet, camera, volume aur display baseline se compare karke restore kiye gaye hain.
- Versions, costs, resource measurements, known limits, backup, rollback aur owner instructions documented hain.

## 14. Sabse pehla engineering session

1. RAJ PC aur laptop par actual source path, Git remote identity, branch, HEAD aur active launch commands ka sanitized manifest banao.
2. Existing handoff, updated QA files aur preliminary edits compare karo. Missing source mile to backup se separate staging copy verify karo.
3. Allowlisted code aur databases ke consistent backups ka isolated restore test karo.
4. Baseline availability, resource use aur B01/B02 reproduction record karo.
5. First working milestone ke liye PC par Calculator launch, independent proof, offline case aur Telegram help ko choose karo.

**First decision point** — Agar PC aksar off rehta hai to Telegram ki availability requirement owner ke saath lock karo. Default PC-hosted gateway hai. Extra always-on server, cloud hosting ya paid subscription automatically provision nahi hogi.

