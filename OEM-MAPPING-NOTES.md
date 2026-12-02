# OEM layout extraction

The MK4100 source model is **JYK200 104M**. Its bundled layout has 104 displayed keys and sparse matrix indices up to 124. The physical MK1300 source model is **JYK61**, with 61 displayed keys.

The utility keeps the two index spaces separate:

- source_key_index identifies a virtual key in the full-size MK4100 OEM layout.
- led_index identifies a physical LED address in the compact MK1300 OEM JYK61 layout.

The files mk1300/oem_mk4100_104m_layout.json and mk1300/oem_mk1300_jyk61_layout.json contain only the device metadata and layout fields needed by the recovery page. For example, OEM JYK61 assigns Esc index 0; the third-party compact layout previously used by this project listed Esc as 21. The target LED address must come from JYK61.

The MK4100 OEM renderer's single-key RGB routine computes the byte offset as 3 * key_index and places the three RGB bytes in the command payload. The utility uses the MK1300 OEM target index for this offset. No keymap or firmware operation is used by the recovery page.

K42 and K56 remain site identifiers whose target LED addresses are not established. Duplicate Alt/Ctrl labels also remain unresolved until their physical side is established. These entries are excluded from writes until the user supplies and visually confirms an address.
