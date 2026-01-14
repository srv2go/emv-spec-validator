# Discover D-PAS Secure Element Contactless Payment Specification
## STUB DOCUMENT FOR POC DEMONSTRATION

**Document Version:** 1.0-DRAFT  
**Status:** POC Stub  
**Classification:** Internal Demo Only

---

## 1. Introduction

### 1.1 Purpose

This specification defines the requirements for Secure Element (SE) based contactless payment implementations using Discover D-PAS. The Secure Element provides a hardware-based trusted environment for storing and processing payment credentials.

### 1.2 Scope

This document covers:
- Embedded Secure Element (eSE) implementations
- UICC-based Secure Element implementations
- Contactless interface requirements
- Cryptographic operations within the SE
- Personalization and lifecycle management

### 1.3 Audience

- Card and applet developers
- SE manufacturers
- Terminal vendors
- Mobile device OEMs
- Payment service providers

---

## 2. Architecture Overview

### 2.1 System Components

```
┌─────────────────────────────────────────────────────────────┐
│                    MOBILE DEVICE                             │
│  ┌─────────────────┐  ┌─────────────────┐                   │
│  │   Payment App   │  │   Wallet App    │                   │
│  │   (UI/UX)       │  │   (Management)  │                   │
│  └────────┬────────┘  └────────┬────────┘                   │
│           │                     │                            │
│  ┌────────┴─────────────────────┴────────┐                  │
│  │         Secure Element Access API      │                  │
│  └────────────────────┬──────────────────┘                  │
│                       │                                      │
│  ┌────────────────────┴──────────────────┐                  │
│  │           SECURE ELEMENT              │                  │
│  │  ┌─────────────┐  ┌─────────────┐     │                  │
│  │  │  D-PAS      │  │   CRS       │     │                  │
│  │  │  Applet     │  │   Applet    │     │                  │
│  │  └─────────────┘  └─────────────┘     │                  │
│  └────────────────────┬──────────────────┘                  │
│                       │                                      │
│  ┌────────────────────┴──────────────────┐                  │
│  │        Contactless Frontend (CLF)     │                  │
│  └────────────────────┬──────────────────┘                  │
└───────────────────────┼─────────────────────────────────────┘
                        │ RF Interface
                        ▼
                ┌───────────────┐
                │    Terminal   │
                └───────────────┘
```

### 2.2 Secure Element Types

| SE Type | Location | Management | Use Case |
|---------|----------|------------|----------|
| eSE | Device motherboard | OEM | OEM-controlled payments |
| UICC SE | SIM card | MNO | Carrier-managed payments |
| SD SE | MicroSD | Third party | Removable SE |

---

## 3. D-PAS Applet Specification

### 3.1 Applet Identification

- **AID:** A0000001523010
- **PIX:** 1010 (Production), 2020 (Test)
- **Version:** 01.00

### 3.2 File Structure

```
MF
└── ADF (D-PAS)
    ├── EF.DIR
    ├── EF.FCI
    ├── EF.ODA (Offline Data Authentication)
    ├── EF.CDOL (Card Data Object List)
    └── EF.RECORDS
        ├── Record 1: Track 2 Equivalent
        ├── Record 2: Cardholder Name
        └── Record 3: Issuer Data
```

### 3.3 Supported Commands

| Command | CLA | INS | Description |
|---------|-----|-----|-------------|
| SELECT | 00 | A4 | Select application |
| GPO | 80 | A8 | Get Processing Options |
| READ RECORD | 00 | B2 | Read application data |
| GET DATA | 80 | CA | Get data object |
| COMPUTE CRYPTOGRAPHIC CHECKSUM | 80 | 2A | Generate cryptogram |

---

## 4. Transaction Processing

### 4.1 Contactless Transaction Flow

1. **Collision Detection**
   - Terminal activates RF field
   - Card responds to REQA/REQB
   - Anti-collision completed

2. **Application Selection**
   - Terminal sends SELECT PPSE
   - SE returns supported applications
   - Terminal selects D-PAS AID

3. **Initiate Processing**
   - Terminal sends GET PROCESSING OPTIONS
   - SE validates PDOL data
   - SE returns AIP and AFL

4. **Read Application Data**
   - Terminal reads records per AFL
   - SE returns Track 2 equivalent data
   - SE returns additional application data

5. **Offline Data Authentication**
   - Terminal performs SDA/DDA/CDA
   - SE provides signed data if CDA
   - Authentication result recorded

6. **Cardholder Verification**
   - CVM selection per TTQ and CTQ
   - No CVM for low-value transactions
   - CDCVM for mobile device verification

7. **Cryptogram Generation**
   - SE generates ARQC
   - Cryptogram includes ATC and UN
   - Response includes IAD

8. **Completion**
   - RF field deactivated
   - Transaction data stored
   - ATC incremented

### 4.2 State Transitions

```
                    ┌──────────┐
                    │  IDLE    │
                    └────┬─────┘
                         │ SELECT
                    ┌────▼─────┐
                    │ SELECTED │
                    └────┬─────┘
                         │ GPO
                    ┌────▼─────┐
                    │  ACTIVE  │
                    └────┬─────┘
                         │ READ/GEN_AC
                    ┌────▼─────┐
                    │PROCESSING│
                    └────┬─────┘
                         │ Complete
                    ┌────▼─────┐
                    │COMPLETED │
                    └────┬─────┘
                         │
                    ┌────▼─────┐
                    │  IDLE    │
                    └──────────┘
```

---

## 5. Security Specifications

### 5.1 Cryptographic Algorithms

| Function | Algorithm | Key Size |
|----------|-----------|----------|
| Session Key Derivation | AES | 128-bit |
| MAC Generation | AES-CMAC | 128-bit |
| ODA Signature | RSA | 2048-bit |
| Dynamic Signature | RSA/ECC | 2048/256-bit |

### 5.2 Key Hierarchy

```
Issuer Master Key (IMK-AC)
├── Card Key (MK-AC)
│   └── Session Key (SK-AC)
│       └── ARQC
│
Issuer Master Key (IMK-SMI)
├── Card Key (MK-SMI)
│   └── Script MAC Key
│
CA Public Key
└── Issuer Public Key
    └── ICC Public Key
```

### 5.3 Offline Data Authentication

SE SHALL support:
- **SDA**: Static Data Authentication using RSA signature
- **DDA**: Dynamic Data Authentication with ICC signature
- **CDA**: Combined DDA/Cryptogram generation

### 5.4 Attack Mitigations

| Attack Vector | Mitigation |
|---------------|------------|
| Relay Attack | Transaction timing limits, location binding |
| Replay Attack | ATC, unpredictable number |
| Skimming | Cryptogram verification |
| Man-in-the-Middle | Secure messaging |
| Side Channel | Constant-time operations |

---

## 6. Personalization

### 6.1 Personalization Data

| Data Element | Tag | Description |
|--------------|-----|-------------|
| PAN | 5A | Primary Account Number |
| Expiry Date | 5F24 | Application expiration |
| Service Code | 5F30 | Service restrictions |
| Cardholder Name | 5F20 | Name on card |
| Track 2 Data | 57 | Magnetic stripe equivalent |
| IAC Default | 9F0D | Issuer action codes |
| IAC Denial | 9F0E | Decline conditions |
| IAC Online | 9F0F | Online conditions |

### 6.2 Key Loading

Keys SHALL be loaded via:
1. **Pre-personalization**: CA and Issuer public keys
2. **Personalization**: Card keys (MK-AC, MK-SMI, MK-SMC)
3. **Post-issuance**: Key update via issuer scripts

---

## 7. Terminal Requirements

### 7.1 Entry Point Configuration

Terminal SHALL support:
- Contactless reader conforming to ISO 14443
- Status check before activation
- Collision resolution
- Multiple technology support (Type A/B)

### 7.2 Kernel Configuration

For D-PAS (Kernel 6):
- Reader Contactless Transaction Limit
- Reader Contactless Floor Limit
- Reader CVM Required Limit
- Terminal Floor Limit
- Max Transit Fare

### 7.3 Risk Management

Terminal SHALL perform:
- Velocity checking (if supported)
- Floor limit checking
- Random transaction selection
- Exceeds limit checking

---

## 8. Error Handling

### 8.1 SW Codes

| SW1 SW2 | Meaning |
|---------|---------|
| 9000 | Success |
| 6700 | Wrong length |
| 6982 | Security status not satisfied |
| 6983 | Authentication blocked |
| 6984 | Reference data invalidated |
| 6985 | Conditions not satisfied |
| 6A81 | Function not supported |
| 6A82 | File not found |
| 6A88 | Referenced data not found |

### 8.2 Recovery Procedures

| Error Condition | Recovery Action |
|-----------------|-----------------|
| Card blocked | Replace card |
| Key error | Re-personalize |
| Counter overflow | Key rotation |
| RF timeout | Retry transaction |

---

## 9. Performance

### 9.1 Transaction Timing

| Phase | Maximum Duration |
|-------|-----------------|
| Activation | 50ms |
| Selection | 100ms |
| GPO | 150ms |
| Read Records | 100ms |
| ODA (if CDA) | 200ms |
| Generate AC | 100ms |
| **Total** | **500ms** |

### 9.2 Power Consumption

- Active transaction: < 50mW
- Standby: < 1mW
- RF coupling efficiency: > 80%

---

## 10. Compliance Requirements

### 10.1 EMVCo Certification

Products SHALL obtain:
- EMVCo Type Approval (L1)
- EMVCo Type Approval (L2)
- Kernel 6 certification

### 10.2 Discover Certification

Products SHALL complete:
- Discover network certification
- D-PAS compliance testing
- Security evaluation

### 10.3 GlobalPlatform Compliance

SE SHALL comply with:
- GlobalPlatform Card Specification v2.3
- GlobalPlatform Device Secure Element Access Control
- GlobalPlatform Contactless Services

---

## Appendix A: Test Cases

### A.1 Functional Tests

1. **TC001**: SELECT PPSE - Verify correct FCI template
2. **TC002**: SELECT AID - Verify D-PAS selection
3. **TC003**: GPO - Verify AIP/AFL response
4. **TC004**: READ RECORD - Verify Track 2 data
5. **TC005**: GEN AC - Verify ARQC generation

### A.2 Security Tests

1. **ST001**: Invalid PIN handling
2. **ST002**: Blocked card behavior
3. **ST003**: Cryptogram verification
4. **ST004**: ODA verification
5. **ST005**: Secure messaging

---

## Appendix B: Migration from Contact to Contactless

### B.1 Dual Interface Considerations

For cards supporting both contact and contactless:
- Unified ATC across interfaces
- Consistent CVR handling
- Interface precedence rules
- Risk parameter alignment

### B.2 Backward Compatibility

SE implementations SHALL ensure:
- Legacy terminal support
- Fallback to magnetic stripe data
- Graceful degradation

---

**END OF DOCUMENT**

*This is a stub document for POC demonstration purposes only.
Actual D-PAS specifications are available through Discover Network authorized distribution.*
