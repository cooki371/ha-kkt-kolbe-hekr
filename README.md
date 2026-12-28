# KKT Kolbe Hekr for Home Assistant

<img src="custom_components/kkt_kolbe_hekr/brand/icon.png" alt="KKT Kolbe logo" width="96">

Controls KKT Kolbe range hoods with a Hekr module over the local network, without a cloud. These are the hoods that use the **Wisen** app. Newer hoods with a Tuya module (Smart Life app) are not supported.

> **Early release.** Tested with a single hood so far. Not affiliated with KKT Kolbe or Hekr. The KKT Kolbe logo is a trademark of its owner and is not covered by the license of this repository.

## What you get

| Entity | Function |
| --- | --- |
| Fan | Off and four speeds (25, 50, 75, 100 %) |
| Light | White light, on and off |
| Ambient light | Colour and brightness |
| Clean filter | On when the hood asks for a filter cleaning |
| Reset filter warning | Button, not tested on a real hood yet |
| Fan as light | Disabled by default, see below |

Changes made at the hood itself arrive within a few seconds.

**Fan as light** shows the fan as a dimmable light. Enable it if your voice assistant cannot set the speed of a fan. "All lights off" then switches the fan off as well.

## Requirements

- Home Assistant 2026.3 or newer
- A fixed IP address for the hood (set it in your router)
- The **device ID** (`devTid`, starts with `ESP_`) and the **control key** (`ctrlKey`) of the hood

The integration cannot read the device ID and the control key from the hood or from your Wisen account. Treat the control key like a password and never post it in an issue.

Do not reset the hood and do not delete it from the Wisen app, you may not be able to pair it again.

## Installation

1. In Home Assistant open **Settings > Marketplace**, choose **Add from link** and enter the address of this repository.
2. Install **KKT Kolbe Hekr**. If Home Assistant asks for a restart, restart it.
3. Open **Settings > Devices & services > Add integration** and search for **KKT Kolbe Hekr**.
4. Enter the IP address and paste the whole text with the access data from the Wisen app. The integration picks the device ID and the control key out of it. You can also type the two yourself, the device ID on the first line and the control key on the second.

## Colours

Green and blue of the light strip are much brighter than red. The integration corrects this with factors that were matched by eye on one hood. If white looks wrong on yours, please open an issue with your model.
