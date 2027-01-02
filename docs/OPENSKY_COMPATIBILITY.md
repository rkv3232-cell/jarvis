# JARVIS v1.0.0-rc3 — OpenSky & External CUA Compatibility Report (Tier 4)

## Local Availability Probe (`2027-01-02`, Laptop)

| External Stack | Repo / License | Local Checkout | Runtime Status | Role / Integration Strategy |
| :--- | :--- | :---: | :---: | :--- |
| **OpenSky** | `saadkamal/opensky` (MIT) | **Absent** (`D:\Agent anti\opensky` deleted earlier) | **`TEMPLATE_ONLY_MISSING_CHECKOUT`** | `config/opensky.yaml.template` + `ExternalCUAAdapter("opensky")` boundary ready; evaluate on **RAJ PC** only behind `PolicyEngine` + `TaskTruthEngine` |
| **Open Skydive** | Unverified community fork | **Absent** | `NOT_INSTALLED` | Do not install until canonical upstream & license verified |
| **NVIDIA NOCA** | `NVIDIA/NOCA` (Apache-2.0) | Not on Laptop *(cloned on RAJ PC)* | `RAJ_PC_ONLY_BOUNDARY` | Optional cloud-assisted CUA profile behind L3 approval |
| **NVIDIA NemoClaw** | `NVIDIA/NemoClaw` (Apache-2.0) | Not on Laptop *(cloned on RAJ PC)* | `RAJ_PC_ONLY_BOUNDARY` | Optional policy-wrapped sandbox runtime |
| **NVIDIA OpenShell** | `NVIDIA/OpenShell` (Apache-2.0) | Not on Laptop | `BOUNDARY_ONLY` | Heavy runtime; excluded from 8 GB Laptop |
| **Hermes Agent** | Local adapter boundary | Not on Laptop *(cloned on RAJ PC)* | `BOUNDARY_READY` | Checked via `HermesAdapter().detect_installation()` |
| **OpenClaw** | Local adapter boundary | Not on Laptop *(cloned on RAJ PC)* | `BOUNDARY_READY` | Checked via `OpenClawAdapter().detect_installation()` |
| **UI-TARS-desktop** | Archived / CVE-2026-81735 | **Rejected** | **`PERMANENTLY_REJECTED`** | Never install |

## Architectural Rule
Configuration templates are **never** claimed as working integrations. The original FastAPI **JARVIS Brain** remains the sole authoritative control plane.
