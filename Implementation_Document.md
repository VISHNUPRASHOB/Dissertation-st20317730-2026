# Project Implementation Brief: mTLS Performance Evaluation
**Date:** April 13, 2026 | **Version:** 2.0 | **Author:** Antigravity (Assistant)

---

## 1. System Architecture at a Glance
The evaluation utilizes a **Three-Tier Simulation** to measure the impact of identity-based security on network latency.

| Component | Responsibility | Technical Stack |
| :--- | :--- | :--- |
| **PKI (Identity)** | Dynamic X.509 Certificate Issuance | Python Cryptography |
| **Cloud Server** | Secured REST Endpoint (FastAPI) | TLS 1.2/1.3 Handshake |
| **Edge Node** | Simulated High-Frequency IoT Client | Requests / SSL Context |

---

## 2. Core Challenge & Resolution
Prior to benchmarking, a stability issue was identified in the certificate handshake process.

| Case | Challenge (Issue) | Resolution (Fix) |
| :--- | :--- | :--- |
| **Identity** | `SSL: CERTIFICATE_VERIFY_FAILED` | Injected **Subject Alternative Name (SAN)** and AKI extensions into PKI. |
| **Handshake** | Handshake timeouts on initial boot. | Implemented **Exponential Backoff Health-Checks** in the runner logic. |
| **Latency** | Network jitter skewing results. | Switched to **Process-Level Isolation** for clean benchmarking. |

---

## 3. Mathematical Analysis
We evaluate security overhead using three primary metrics:

*   **Mean Latency ($L$):** $\frac{\sum t_i}{N}$ (The baseline response time).
*   **Security Overhead ($O$):** $L_{mTLS} - L_{TLS}$ (The raw cost of mutual authentication).
*   **Impact Percentage ($P$):** $\left(\frac{O}{L_{TLS}}\right) \times 100\%$ (The relative performance degradation).

---

## 4. Performance Scorecard (Readings)
*Captured using a 10-iteration cycle with a multi-part document payload.*

| Benchmark Metric | Standard TLS | Mutual TLS | Delta (Overhead) |
| :--- | :--- | :--- | :--- |
| **AVG Latency** | **1022.35 ms** | **1030.69 ms** | **+8.34 ms** |
| Max Latency | 1071.89 ms | 1087.15 ms | +15.26 ms |
| Peak Throughput | 21.96 KB/s | 21.78 KB/s | -0.18 KB/s |

> [!TIP]
> **Key Finding:** The implementation of mTLS introduces a negligible overhead of only **0.82%**, making it highly viable for production security environments.

---

## 5. Strategic Recommendation
The current **RSA-2048** handshake is stable but heavy. For future edge hardware with lower CPU cycles, transitioning to **ECDSA (Elliptic Curve)** is recommended to reduce the overhead even further while maintaining a Zero-Trust posture.
