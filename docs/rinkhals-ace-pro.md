# ACE Pro slot display on the Kobra S1

Printbuddy reads one four-slot Anycubic ACE Pro through the Kobra S1's Rinkhals Moonraker connection. The printer card shows the slots in physical order, from 1 through 4.

## Display requirements

- Identify the unit from the hardware information that Rinkhals reports through Moonraker.
- Use gate occupancy to show whether each slot holds filament. Rinkhals can retain material and color after a spool is removed.
- Show the reported material and color for occupied slots. Highlight the selected gate when Rinkhals identifies it.
- Refresh the display with printer status. Omit the unit when the current status cannot identify a supported ACE.
- Keep the slot display read-only. Tool mapping and multicolor dispatch belong to the second stage of [issue 73](https://github.com/vmhomelab/printbuddy/issues/73).

## Hardware acceptance test

1. Read the printer's `mmu` and `mmu_machine` status through Moonraker.
2. Open the connected printer card in Printbuddy.
3. Compare the four numbered slots with the reported gate order, occupancy, materials, and colors.
4. If Rinkhals reports an active gate, compare it with the highlight on the card.
5. Make sure that empty slots with retained metadata appear empty and that the card offers no ACE slot commands.

Rinkhals exposes the ACE through its Happy Hare-compatible Moonraker interface. [Rinkhals ACE implementation](https://github.com/rinkhals-community/Rinkhals/blob/master/files/4-apps/home/rinkhals/apps/40-moonraker/mmu_ace.py)
