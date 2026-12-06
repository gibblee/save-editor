# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

For now, one person: the owner, editing their own GTA VI story saves on their PS5 from a Windows PC. Friends (Tom) and paying clients are possible later, not current users.

## Product Purpose

A local GTA VI (PS5) story-save editor. It pulls saves off the console, decrypts them, edits them byte-for-byte, re-encrypts them and sends them back. Success means a boosted save loads in game with nothing broken and the original is always kept on the PC.

## Positioning

Runs on the owner's own PC against their own console. It combines the edit engines of several community editors (Save Garage, Neon Tide and XenoKing data) in one place, with a strict safety chain: copies only, readback checks and a backup of the original before any send.

## Operating Context

- PS5 Data Transfer pairing, with a power-button confirmation on the console during import.
- GarlicSaves decrypt and encrypt, which needs a key derivation of about 15 s.
- The user deletes the GTA VI save on the PS5 themself before each transfer. All actions on the PS5 are theirs.
- Runs as a local engine on port 46606, shown in a native window (`GTA6 Editor.exe`, Rust) or a browser. It must not run at the same time as CloudHexer (ports 1004-1006).

## Capabilities and Constraints

- **Main flow (first plane):**
  1. Import from the PS5.
  2. Mega save (unlock all: clothes, outfits, money, stats, vehicles).
  3. Send back to the PS5.
- **Advanced (second plane):** wardrobe, outfits, hair and body, stats, ammo, position, vehicles, reports and hex.
- UI language is English.
- Money changes need explicit consent.
- The editor never writes over the user's normal outfits.
- The editor never shows or asks for the PSN password or the GarlicSaves key.
- Every send needs the user's confirmation first.

## Brand Commitments

The user asked for a simple redesign that looks like Catppuccin (soft pastel palette on a dark base). This visual reference is binding.

## Evidence on Hand

There are no testimonials, client logos or pricing, and none may be invented.

## Product Principles

1. Safe before powerful: copies only, verify on readback and keep the original on the PC.
2. One obvious path: import, boost, send. Everything else waits in Advanced.
3. Say what will happen to the console before it happens.
4. Never block or hide a running transfer.
