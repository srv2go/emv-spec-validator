# Apple iOS NFC Access for Third-Party Wallets (EEA)

**Document Type:** Industry Update Reference  
**Version:** 1.0  
**Last Updated:** 2024  
**Status:** ESAVE Knowledge Base - Current Events Reference

---

## 1. Background: Digital Markets Act (DMA)

### What is the DMA?
The **Digital Markets Act (DMA)** is European Union legislation that:
- Came into force in November 2022
- Targets large technology "gatekeepers"
- Aims to ensure fair competition in digital markets
- Requires interoperability and access to core platform services

### How it Affects Apple
Apple was designated as a "gatekeeper" under the DMA for:
- iOS operating system
- App Store
- Safari browser

Under the DMA, Apple is required to open access to certain platform capabilities, including **NFC** functionality for payments.

---

## 2. Apple's NFC Opening in the EEA

### What Changed?
Starting with iOS 17.4 (released February 2024) in the European Economic Area (EEA):

1. **Third-party wallet apps can access NFC** for contactless payments
2. Apps no longer need to route through Apple Pay
3. Developers can use the **Secure Element (SE)** for payment credential storage
4. Banks and payment networks can offer their own NFC payment experiences

### Key Technical Components

#### CardSession API
Apple introduced the `CardSession` API that allows:
- Third-party apps to handle NFC contactless transactions
- Access to the Secure Element for credential storage
- Direct communication with payment terminals

#### Entitlements Required
To use NFC for payments in the EEA, apps need:
- `com.apple.developer.proximity-reader.identity-access` (optional)
- Payment card provisioning entitlements
- Compliance with Apple's security requirements

---

## 3. EEA Countries

The European Economic Area includes:

**EU Member States (27):**
Austria, Belgium, Bulgaria, Croatia, Cyprus, Czech Republic, Denmark, Estonia, Finland, France, Germany, Greece, Hungary, Ireland, Italy, Latvia, Lithuania, Luxembourg, Malta, Netherlands, Poland, Portugal, Romania, Slovakia, Slovenia, Spain, Sweden

**EFTA EEA States (3):**
Iceland, Liechtenstein, Norway

**Note:** Switzerland is NOT part of the EEA.

---

## 4. Implications for Payment Networks

### For HCE Implementations
Payment networks considering HCE on iOS should evaluate:

1. **Architecture Options:**
   - Cloud-based HCE (credentials in cloud)
   - Device-based HCE (credentials on device, outside SE)
   - Hybrid approaches

2. **Security Considerations:**
   - Without SE, rely on software security measures
   - Limited Use Keys (LUK) for transaction security
   - Device attestation (DeviceCheck API)
   - Token-based approach with TSP integration

3. **CardSession API Integration:**
   - Handle NFC field detection
   - Process APDU commands from terminal
   - Generate cryptograms for transactions

### For Secure Element Implementations
If using the SE:

1. **Advantages:**
   - Hardware-protected credential storage
   - Higher security assurance
   - Similar security model to Apple Pay

2. **Challenges:**
   - SE provisioning complexity
   - Need for SE access agreements
   - Testing and certification requirements

---

## 5. Technical Implementation Considerations

### Transaction Flow (Third-Party Wallet)

1. User brings iPhone near terminal
2. iOS detects NFC field
3. CardSession API notifies app
4. App presents payment credentials
5. App handles APDU exchange with terminal
6. App generates cryptogram (ARQC for online, TC for offline)
7. Transaction proceeds through payment network

### Key Differences from Apple Pay

| Aspect | Apple Pay | Third-Party Wallet |
|--------|-----------|-------------------|
| NFC Control | Apple | App developer |
| Credential Storage | SE (always) | SE or app-managed |
| User Auth | Face ID/Touch ID | App-defined |
| Liability | Apple framework | Developer responsibility |

### EMV Compliance Requirements

Third-party wallets must still comply with:
- EMV Contactless specifications (Books A-D)
- Payment network certification requirements
- PCI DSS for credential handling
- Local payment scheme rules

---

## 6. Common Misconceptions

### ❌ WRONG: "EEA means Easy Edge API"
✅ CORRECT: EEA = European Economic Area (geographic region of 30 countries)

### ❌ WRONG: "Apple fully opened NFC globally"
✅ CORRECT: NFC access is currently limited to EEA countries due to DMA requirements

### ❌ WRONG: "Third-party wallets can bypass all Apple security"
✅ CORRECT: Apps must still meet Apple's security requirements and entitlement criteria

### ❌ WRONG: "HCE is the only option for third-party wallets"
✅ CORRECT: Both HCE and SE-based implementations are possible

---

## 7. Timeline

| Date | Event |
|------|-------|
| Nov 2022 | Digital Markets Act enters into force |
| Sep 2023 | Apple designated as "gatekeeper" |
| Feb 2024 | iOS 17.4 released with NFC access in EEA |
| Mar 2024 | Third-party apps can apply for entitlements |
| Ongoing | Payment networks developing iOS integrations |

---

## 8. Recommendations for Payment Networks

1. **Assess Business Case:**
   - Evaluate EEA market opportunity
   - Consider development and certification costs
   - Determine SE vs HCE approach

2. **Technical Planning:**
   - Review CardSession API documentation
   - Plan EMV contactless certification
   - Design token provisioning flow

3. **Compliance:**
   - Ensure EMV compliance
   - Meet payment network requirements
   - Implement PCI DSS controls

4. **Testing:**
   - Develop comprehensive test plans
   - Test across EEA markets
   - Validate terminal compatibility

---

*This document provides factual information about Apple's NFC opening in the EEA. For implementation guidance, consult Apple's developer documentation and relevant payment network specifications.*
