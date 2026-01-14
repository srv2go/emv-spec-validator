# EMV Transaction Flow Reference

**Document Type:** EMV Technical Reference  
**Version:** 1.0  
**Source:** Based on EMV Book 3 (Application Specification), EMV Book 4 (Cardholder, Attendant and Acquirer Interface)  
**Status:** ESAVE Knowledge Base - Authoritative Reference

---

## 1. EMV Contact Transaction Flow

The EMV contact transaction follows a specific sequence of steps. Understanding this flow is essential for specification validation.

### 1.1 Complete Transaction Phases

```
┌─────────────────────────────────────────────────────────────────┐
│              EMV CONTACT TRANSACTION FLOW                       │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Phase 1: APPLICATION SELECTION                                 │
│  ├── Terminal reads PSE (Payment System Environment)            │
│  ├── Terminal selects application by AID                        │
│  └── Card returns FCI (File Control Information)                │
│                                                                 │
│  Phase 2: INITIATE APPLICATION PROCESSING                       │
│  ├── Terminal sends GET PROCESSING OPTIONS (GPO)                │
│  ├── Data includes PDOL elements                                │
│  └── Card returns AIP + AFL                                     │
│                                                                 │
│  Phase 3: READ APPLICATION DATA                                 │
│  ├── Terminal reads records per AFL                             │
│  └── Gets cardholder data, certificates, etc.                   │
│                                                                 │
│  Phase 4: OFFLINE DATA AUTHENTICATION (ODA)                     │
│  ├── SDA: Verify static signed data                             │
│  ├── DDA: Verify dynamic signature                              │
│  └── CDA: Combined with cryptogram generation                   │
│  NOTE: ODA authenticates card data, NOT transaction!            │
│                                                                 │
│  Phase 5: PROCESSING RESTRICTIONS                               │
│  ├── Check application version number                           │
│  ├── Check application usage control                            │
│  └── Check application effective/expiration dates               │
│                                                                 │
│  Phase 6: CARDHOLDER VERIFICATION (CVM)                         │
│  ├── Execute CVM list from card                                 │
│  ├── Options: PIN, Signature, CDCVM, No CVM                     │
│  └── Record result in CVR                                       │
│                                                                 │
│  Phase 7: TERMINAL RISK MANAGEMENT                              │
│  ├── Floor limit checking                                       │
│  ├── Random transaction selection                               │
│  └── Velocity checking                                          │
│                                                                 │
│  Phase 8: TERMINAL ACTION ANALYSIS                              │
│  ├── Compare TVR with IAC/TAC                                   │
│  └── Determine: Online, Offline Approval, or Decline            │
│                                                                 │
│  Phase 9: CARD ACTION ANALYSIS (First GENERATE AC)              │
│  ├── Terminal sends GENERATE AC with CDOL1 data                 │
│  ├── Card performs card risk management                         │
│  └── Card returns: ARQC (online), TC (approve), or AAC (decline)│
│                                                                 │
│  Phase 10: ONLINE PROCESSING (if ARQC)                          │
│  ├── Terminal sends authorization request with ARQC             │
│  ├── Issuer verifies ARQC                                       │
│  ├── Issuer returns response with ARPC                          │
│  └── Terminal may receive issuer scripts                        │
│                                                                 │
│  Phase 11: ISSUER AUTHENTICATION                                │
│  ├── Card verifies ARPC from issuer                             │
│  └── Confirms issuer authenticity                               │
│                                                                 │
│  Phase 12: SECOND GENERATE AC (Completion)                      │
│  ├── Terminal sends second GENERATE AC with CDOL2               │
│  ├── Card returns TC (approved) or AAC (declined)               │
│  └── Transaction complete                                       │
│                                                                 │
│  Phase 13: ISSUER SCRIPT PROCESSING                             │
│  ├── Execute Script 71 (before final AC)                        │
│  └── Execute Script 72 (after final AC)                         │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## 2. Key Distinction: ODA vs Online Authentication

### 2.1 Offline Data Authentication (ODA)

**Purpose:** Authenticate the CARD itself (is this a genuine card?)

**Methods:**
| Method | How it Works | Security Level |
|--------|-------------|----------------|
| SDA | Verify static signed data with CA public key | Basic |
| DDA | Verify dynamic signature using card's private key | Better |
| CDA | DDA + cryptogram in single step | Best for contact |

**What ODA Proves:**
- Card data has not been modified
- Card was issued by legitimate issuer
- (For DDA/CDA) Card possesses the private key

**What ODA Does NOT Do:**
- Does NOT authenticate the transaction
- Does NOT involve the issuer
- Does NOT generate ARQC

### 2.2 Online Authentication (ARQC)

**Purpose:** Authenticate the TRANSACTION with the issuer

**How it Works:**
1. Card generates ARQC using transaction data + card key
2. ARQC sent to issuer in authorization request
3. Issuer verifies ARQC (proves genuine card participated)
4. Issuer responds with ARPC (proves genuine issuer)

**What ARQC Proves:**
- Genuine card participated in THIS transaction
- Transaction data has not been modified
- Card's secret key was used

---

## 3. Cryptogram Generation Details

### 3.1 When Each Cryptogram is Generated

| Cryptogram | Meaning | When Generated | Next Step |
|------------|---------|----------------|-----------|
| **ARQC** | Online Authorization Request | Card requests online auth | Send to issuer |
| **TC** | Transaction Certificate | Offline approval | Transaction complete |
| **AAC** | Application Authentication Cryptogram | Decline | Transaction rejected |

### 3.2 ARQC Generation (Detailed)

**Inputs to ARQC calculation:**
1. Amount Authorized (9F02)
2. Amount Other (9F03)
3. Terminal Country Code (9F1A)
4. Terminal Verification Results (95)
5. Transaction Currency Code (5F2A)
6. Transaction Date (9A)
7. Transaction Type (9C)
8. Unpredictable Number (9F37)
9. Application Interchange Profile (82)
10. Application Transaction Counter (9F36)
11. Issuer Application Data (9F10 - CVR, counters, etc.)

**Key Derivation:**
```
Master Key (in card) 
    ↓ + PAN + PSN
Derived Key (UDK) 
    ↓ + ATC
Session Key (SK)
    ↓
ARQC = MAC(SK, transaction_data)
```

**Algorithm:** 
- 3DES-based MAC (ISO 9797-1 Algorithm 3) for older cards
- AES-CMAC for newer implementations

---

## 4. EMV Contactless Transaction Flow

Contactless transactions are optimized for speed (< 500ms).

### 4.1 Contactless Flow (Simplified)

```
┌─────────────────────────────────────────────────────────────────┐
│           EMV CONTACTLESS TRANSACTION FLOW                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│  Step 1: COLLISION DETECTION                                    │
│  └── Ensure only one card in field                              │
│                                                                 │
│  Step 2: PPSE SELECTION                                         │
│  ├── Terminal selects 2PAY.SYS.DDF01                            │
│  └── Card returns available AIDs                                │
│                                                                 │
│  Step 3: APPLICATION SELECTION                                  │
│  └── Terminal selects payment application by AID                │
│                                                                 │
│  Step 4: GET PROCESSING OPTIONS                                 │
│  ├── Terminal sends GPO with PDOL data                          │
│  ├── Card may return cryptogram in GPO response (fast path)     │
│  └── Or returns AIP + AFL for further processing                │
│                                                                 │
│  Step 5: READ RECORDS (if needed)                               │
│  └── Read records specified in AFL                              │
│                                                                 │
│  Step 6: ODA (if required by kernel)                            │
│  ├── fDDA (fast DDA) for contactless                            │
│  └── May be combined with GPO response                          │
│                                                                 │
│  Step 7: CVM (if required)                                      │
│  ├── CDCVM (Consumer Device CVM)                                │
│  ├── Online PIN                                                 │
│  └── Or No CVM (under CVM limit)                                │
│                                                                 │
│  Step 8: GENERATE AC (if not in GPO)                            │
│  └── Card returns ARQC or TC                                    │
│                                                                 │
│  Step 9: FIELD OFF                                              │
│  └── Card removed from field                                    │
│                                                                 │
│  Step 10: ONLINE PROCESSING (if ARQC)                           │
│  └── Similar to contact flow                                    │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
```

### 4.2 Contactless Timing Requirements

| Phase | Maximum Time |
|-------|-------------|
| Total transaction (tap to completion) | 500 ms |
| Selection + GPO | 100-150 ms |
| Read records | 50-100 ms |
| ODA | 100-200 ms |
| Generate AC | 50-100 ms |

---

## 5. Common Errors in Understanding EMV

### ❌ ERROR: "ARQC is generated during offline data authentication"
✅ CORRECT: ARQC is for ONLINE authorization. ODA (SDA/DDA/CDA) is separate and authenticates the card, not the transaction.

### ❌ ERROR: "Terminal generates the cryptogram"
✅ CORRECT: The CARD generates all cryptograms (ARQC/TC/AAC). Terminal only provides input data.

### ❌ ERROR: "ODA and online authentication are the same"
✅ CORRECT: ODA authenticates the card offline. ARQC/ARPC authenticate the transaction online with the issuer.

### ❌ ERROR: "CVV is part of cryptogram generation"
✅ CORRECT: CVV/CVC is a static value. ARQC is dynamically computed for each transaction.

---

## 6. References

- EMV Book 3: Application Specification (Sections 6, 7, 10)
- EMV Book 2: Security and Key Management (Section 8)
- EMV Book 4: Cardholder, Attendant and Acquirer Interface
- EMV Contactless Book A: Architecture and General Requirements
- EMV Contactless Book C: Kernel Specifications

---

*This document is part of the ESAVE authoritative knowledge base.*
