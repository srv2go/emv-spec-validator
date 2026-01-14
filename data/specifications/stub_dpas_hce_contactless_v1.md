# Discover D-PAS HCE Contactless Payment Specification
## STUB DOCUMENT FOR POC DEMONSTRATION

**Document Version:** 1.0-DRAFT  
**Status:** POC Stub  
**Classification:** Internal Demo Only

---

## 1. Scope

This specification defines the requirements for Host Card Emulation (HCE) based contactless payment using Discover D-PAS (Discover Payment Application Specification). This document covers the card application, terminal interface, and cloud-based payment infrastructure requirements.

### 1.1 Applicability

This specification applies to:
- Mobile payment applications implementing D-PAS HCE
- Payment terminals supporting Discover contactless acceptance
- Token Service Providers (TSP) managing Discover tokens
- Issuer backend systems processing HCE transactions

### 1.2 Normative References

- EMV Contactless Specifications for Payment Systems, Book A-D
- EMV Payment Tokenisation Specification
- ISO/IEC 14443 Parts 1-4
- ISO/IEC 7816 Parts 1-4

---

## 2. Definitions and Abbreviations

| Term | Definition |
|------|------------|
| D-PAS | Discover Payment Application Specification |
| HCE | Host Card Emulation |
| DPAN | Device Primary Account Number (Token) |
| FPAN | Funding Primary Account Number |
| LUK | Limited Use Key |
| ATC | Application Transaction Counter |
| ARQC | Authorization Request Cryptogram |
| TSP | Token Service Provider |
| TEE | Trusted Execution Environment |

---

## 3. Transaction Flow

### 3.1 High-Level Flow

The D-PAS HCE contactless transaction SHALL follow this sequence:

1. **Application Activation**
   - User launches payment application
   - Application verifies device security state
   - Payment credentials retrieved from secure storage

2. **PPSE Selection**
   - Terminal sends SELECT PPSE command
   - Application responds with supported AIDs
   - D-PAS AID: A0000001523010

3. **Application Selection**
   - Terminal selects D-PAS application
   - Application returns FCI with PDOL

4. **Get Processing Options**
   - Terminal sends GPO with PDOL data
   - Application generates AIP and AFL
   - Application increments ATC

5. **Read Application Data**
   - Terminal reads records per AFL
   - DPAN, expiry, and track data returned

6. **Generate Cryptogram**
   - Application generates ARQC using LUK
   - Cryptogram and application data returned

7. **Transaction Completion**
   - Terminal completes transaction
   - Cloud notification sent to TSP

### 3.2 State Machine

```
[IDLE] --> [ACTIVATED] --> [SELECTED] --> [GPO_COMPLETE] --> [DATA_READ] --> [CRYPTO_GEN] --> [COMPLETE]
                                                                                                   |
                                                                                              [IDLE]
```

---

## 4. Security Requirements

### 4.1 Key Management

#### 4.1.1 Limited Use Keys (LUK)

The application SHALL implement Limited Use Keys:
- LUKs SHALL be derived from issuer master keys
- Each LUK SHALL have a limited transaction count
- LUK SHALL expire after configurable time period
- New LUKs SHALL be provisioned before exhaustion

#### 4.1.2 Key Derivation

LUK derivation SHALL use:
- AES-256 for key derivation
- Unique derivation data per LUK
- Secure random number generation

### 4.2 Device Authentication

The application SHALL verify device integrity:
- Android SafetyNet / Play Integrity attestation
- iOS DeviceCheck attestation
- Root/jailbreak detection
- Emulator detection

### 4.3 Cryptogram Generation

ARQC generation SHALL:
- Use AES-CMAC algorithm
- Include ATC in derivation
- Include unpredictable number
- Follow EMV cryptogram specification

---

## 5. Data Elements

### 5.1 Card Data Elements

| Tag | Name | Length | Presence |
|-----|------|--------|----------|
| 9F26 | Application Cryptogram | 8 | Mandatory |
| 9F27 | Cryptogram Information Data | 1 | Mandatory |
| 9F10 | Issuer Application Data | Var | Mandatory |
| 9F36 | Application Transaction Counter | 2 | Mandatory |
| 9F6C | Card Transaction Qualifiers | 2 | Mandatory |
| 57 | Track 2 Equivalent Data | Var | Mandatory |
| 9F6E | Form Factor Indicator | 4 | Mandatory |

### 5.2 Terminal Data Elements

| Tag | Name | Description |
|-----|------|-------------|
| 9F02 | Amount Authorized | Transaction amount |
| 9F03 | Amount Other | Cashback amount |
| 9F1A | Terminal Country Code | ISO country code |
| 5F2A | Transaction Currency Code | ISO currency code |
| 9A | Transaction Date | YYMMDD format |
| 9C | Transaction Type | 00 = Purchase |
| 9F37 | Unpredictable Number | Random 4 bytes |

---

## 6. Error Handling

### 6.1 Error Conditions

The application SHALL handle:

| Error | Response | User Action |
|-------|----------|-------------|
| LUK Exhausted | SW 6985 | Refresh credentials |
| Device Tampered | SW 6983 | Contact issuer |
| Invalid Command | SW 6700 | N/A |
| Conditions Not Satisfied | SW 6985 | Retry |

### 6.2 Decline Handling

On decline:
- Application SHALL NOT increment ATC
- Decline reason SHALL be logged
- User SHALL be notified appropriately

---

## 7. Performance Requirements

### 7.1 Timing Requirements

| Operation | Maximum Time |
|-----------|-------------|
| Application Selection | 100ms |
| GPO Processing | 150ms |
| Record Read | 50ms per record |
| Cryptogram Generation | 100ms |
| **Total Transaction** | **500ms** |

### 7.2 Resource Constraints

- Maximum memory usage: 50MB
- Battery impact: < 5% per 100 transactions
- Network usage: < 10KB per transaction

---

## 8. Compliance

### 8.1 EMV Compliance

This specification complies with:
- EMV Contactless Book A: Architecture and General Requirements
- EMV Contactless Book B: Entry Point Specification  
- EMV Contactless Book C-6: Kernel 6 Specification (Discover)
- EMV Contactless Book D: Communication Protocol Specification

### 8.2 PCI Compliance

Implementations SHALL comply with:
- PCI DSS v4.0 for cardholder data protection
- PCI SSF for software security
- PCI PIN Security for PIN handling (if applicable)

---

## 9. Implementation Guidelines

### 9.1 Mobile SDK Integration

Issuers SHOULD use the D-PAS Mobile SDK which provides:
- Secure credential storage
- LUK management
- Cryptogram generation
- Device attestation

### 9.2 Testing Requirements

Before production:
- Complete EMVCo L1 and L2 testing
- Discover certification testing
- Security penetration testing
- Performance benchmarking

---

## Appendix A: APDU Command Reference

### SELECT PPSE
```
CLA: 00
INS: A4
P1:  04
P2:  00
Lc:  0E
Data: 325041592E5359532E4444463031
Le:  00
```

### SELECT D-PAS Application
```
CLA: 00
INS: A4
P1:  04
P2:  00
Lc:  07
Data: A0000001523010
Le:  00
```

### GET PROCESSING OPTIONS
```
CLA: 80
INS: A8
P1:  00
P2:  00
Lc:  [PDOL Length]
Data: [PDOL Data]
Le:  00
```

---

## Appendix B: Test Vectors

### Sample DPAN
```
DPAN: 6011111111111117
Expiry: 1225
Service Code: 201
```

### Sample Cryptogram Input
```
Amount: 000000001000
Currency: 0840
Country: 0840
Date: 241115
Type: 00
UN: 12345678
ATC: 0001
```

---

**END OF DOCUMENT**

*This is a stub document for POC demonstration purposes only. 
Actual D-PAS specifications are available through Discover Network authorized distribution.*
