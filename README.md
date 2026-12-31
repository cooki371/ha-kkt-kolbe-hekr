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
| Reset filter warning | Button, press it after you have cleaned the filter |
| Set clock | Button, sets the clock on the panel to the time of Home Assistant |
| Set clock automatically | Switch, off by default. Sets the clock every night at 4:00, the hood beeps once |
| Fan as light | Disabled by default, see below |

Changes made at the hood itself arrive within a few seconds.

**Fan as light** shows the fan as a dimmable light. Enable it if your voice assistant cannot set the speed of a fan. "All lights off" then switches the fan off as well.

## Requirements

- Home Assistant 2026.3 or newer
- A fixed IP address for the hood (set it in your router)
- The **device ID** (`devTid`, starts with `ESP_`) and the **control key** (`ctrlKey`) of the hood

### Get the device ID and the control key

You need the Wisen app on **Android**, with the hood already paired. According to [other users](https://github.com/alryaz/hass-hekr-component#fetching-device_id-and-control_key-for-local-setup) the iPhone app no longer shows these details.

1. Open the Wisen app and open the menu on the left.
2. Choose **Management** and select your hood.
3. Tap the picture of the device at the top **five times**. A message pops up.
4. Tap the message before it disappears. The app confirms that it copied the text, which looks like this:

   ```text
   ESP_2M_AABBCCDDEEFF
   0123456789abcdef0123456789abcdef
   DCInfoBean{dc='null', fromDC='fra', ...}
   ```

5. Paste the whole text during the setup in Home Assistant. The integration picks out the device ID (first line) and the control key (second line) and ignores the rest.

If copying does not work, enter the device ID and the control key in their own fields.

Treat the control key like a password: anyone in your network who has it can control the hood. Never post it in an issue.

Do not reset the hood and do not delete it from the Wisen app, you may not be able to pair it again.

## Installation

[![Open this repository in the Marketplace of your Home Assistant.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=cooki371&repository=ha-kkt-kolbe-hekr&category=integration)

1. Use the button above (Home Assistant 2026.11 or newer). Or open **Settings > Marketplace**, choose **Add from link** and enter the address of this repository.
2. Install **KKT Kolbe Hekr**. If Home Assistant asks for a restart, restart it.
3. Open **Settings > Devices & services > Add integration** and search for **KKT Kolbe Hekr**.
4. Enter the IP address of the hood and paste the text from the Wisen app.

[![Add the integration to your Home Assistant.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=kkt_kolbe_hekr)

## Colours

Green and blue of the light strip are much brighter than red. The integration corrects this with factors that were matched by eye on one hood. If white looks wrong on yours, please open an issue with your model.

## Beta versions and contributions

New features and support for further hoods are published as a pre-release first. You only get these if you turn on **Include pre-releases** in the menu of this repository in the Marketplace. They become a normal release after a test on a real hood.

Pull requests are welcome. Please keep the behaviour of hoods that already work, and add a test with the simulated hood in `tests/`.
