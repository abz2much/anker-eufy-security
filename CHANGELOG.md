# Changelog

All notable changes to this project. The project follows
[Semantic Versioning](https://semver.org/); before 1.0, a minor release may change the
API. release-please writes the entries from the conventional commits.

## [0.2.6](https://github.com/abz2much/anker-eufy-security/compare/v0.2.5...v0.2.6) (2026-12-11)


### Features

* **devices:** a T8970 siren's battery voltage from its raw battery value, graded reported ([6305978](https://github.com/abz2much/anker-eufy-security/commit/63059782c00c7b4ff0d8515a59aab03e573d1b3c))
* **devices:** regenerate the model data from the eufy app's newest data ([f57562b](https://github.com/abz2much/anker-eufy-security/commit/f57562b62b5e60c8042cdedea9ebd2533f126188))
* **station:** DevicesChanged reports the serials whose firmware changed ([e1c893a](https://github.com/abz2much/anker-eufy-security/commit/e1c893ac56f48a1f6d014f86d6213b628c8b7eaa))
* **station:** opt-in managed alarm that repeats an accessory's alarm test ([5220136](https://github.com/abz2much/anker-eufy-security/commit/5220136e59ac0eb2422a6cc1d17c938675161333))
* **station:** tell whether a device's alarm is an accessory's alarm test ([1628dc8](https://github.com/abz2much/anker-eufy-security/commit/1628dc847068ccb14ed64f19fe3d612993239702))


### Bug Fixes

* **events:** keep a doorbell press apart from the detection it shares an id with ([c55a725](https://github.com/abz2much/anker-eufy-security/commit/c55a725a8e736c8dbfca5c840e14a789e2ef5859))
* **p2p:** live streams wait through quiet gaps; a stop's receipt gates the next command ([efb397d](https://github.com/abz2much/anker-eufy-security/commit/efb397d1549dad597114ce8a7f3792ea8e5f80a6))
* **p2p:** report a battery camera's rejected key ([c1f92f0](https://github.com/abz2much/anker-eufy-security/commit/c1f92f0f093b5ed8da306a41aeae73843546c09d))
* **station:** name Video Encryption when an event thumbnail cannot be shown ([4e3147a](https://github.com/abz2much/anker-eufy-security/commit/4e3147a26409116d630dfa98e36beebe9c18c455))


### Documentation

* log the [#268](https://github.com/abz2much/anker-eufy-security/issues/268) and [#270](https://github.com/abz2much/anker-eufy-security/issues/270) ports ([dfd8bf2](https://github.com/abz2much/anker-eufy-security/commit/dfd8bf200db6b43d7450edca108b4cffaf9d4664))

## [0.2.5](https://github.com/abz2much/anker-eufy-security/compare/v0.2.4...v0.2.5) (2026-12-02)


### Bug Fixes

* **station:** read a siren accessory's frames by their type ([#40](https://github.com/abz2much/anker-eufy-security/issues/40)) ([56fa5e4](https://github.com/abz2much/anker-eufy-security/commit/56fa5e41401aed8ff815a76dcaa0403c546476c8))

## [0.2.4](https://github.com/abz2much/anker-eufy-security/compare/v0.2.3...v0.2.4) (2026-12-01)


### Bug Fixes

* **p2p:** send a command's transaction inside its payload, as the app does ([#38](https://github.com/abz2much/anker-eufy-security/issues/38)) ([3aeac7a](https://github.com/abz2much/anker-eufy-security/commit/3aeac7adfc81644273e255d460f9befebae78027))

## [0.2.3](https://github.com/abz2much/anker-eufy-security/compare/v0.2.2...v0.2.3) (2026-12-01)


### Bug Fixes

* admit a copy that adds the recognised name; ping the MCS server after 45 s ([#36](https://github.com/abz2much/anker-eufy-security/issues/36)) ([caacc20](https://github.com/abz2much/anker-eufy-security/commit/caacc209620a77665f0f0d1c14c86e0303d40e9a))

## [0.2.2](https://github.com/abz2much/anker-eufy-security/compare/v0.2.1...v0.2.2) (2026-11-30)


### Bug Fixes

* **devices:** a HomeBase 3's receipt confirms a siren accessory alarm ([6f9b3ec](https://github.com/abz2much/anker-eufy-security/commit/6f9b3eccddc2a560a8338eafc66161e6826724f2))

## [0.2.1](https://github.com/abz2much/anker-eufy-security/compare/v0.2.0...v0.2.1) (2026-11-30)


### Bug Fixes

* **devices:** a siren accessory alarm the station answered reads on until stopped ([0654b71](https://github.com/abz2much/anker-eufy-security/commit/0654b71dfe1288d18d9a026e52a908b6239eb720))

## [0.2.0](https://github.com/abz2much/anker-eufy-security/compare/v0.1.12...v0.2.0) (2026-11-30)


### ⚠ BREAKING CHANGES

* Station.async_quick_response, talkback.QUICK_RESPONSE and talkback.QUICK_RESPONSE_IDS are removed; use Station.async_play_quick_response and Station.async_quick_responses.

### Features

* **devices:** siren accessory alarms through the device-alarm API ([83ebcc8](https://github.com/abz2much/anker-eufy-security/commit/83ebcc86243ec011b526c723f397d77f8483ff6f))
* doorbell quick responses (list and play) from each model's thing description ([84e82cc](https://github.com/abz2much/anker-eufy-security/commit/84e82cc59509c57eec1af3259ebe56b6e1a09c47))


### Bug Fixes

* **p2p:** name the station's own channel in station-level commands, as the eufy app does ([afbd187](https://github.com/abz2much/anker-eufy-security/commit/afbd187e65f3b677eb76161b297bba62d8bdc24f))

## [0.1.12](https://github.com/abz2much/anker-eufy-security/compare/v0.1.11...v0.1.12) (2026-11-29)


### Bug Fixes

* **devices:** name an entry sensor's tamper status Tamper ([33309a5](https://github.com/abz2much/anker-eufy-security/commit/33309a58ae3f5e43506154a6c256b40934e47a2a))

## [0.1.11](https://github.com/abz2much/anker-eufy-security/compare/v0.1.10...v0.1.11) (2026-11-29)


### Features

* **devices:** a motion sensor T8910 reads whether it is in test mode ([4b955a8](https://github.com/abz2much/anker-eufy-security/commit/4b955a84e07533b5e7972eeaa21f08addb47b6b7))
* **devices:** Wall Light Cam S100 lighting: daily white and themes ([597d1d7](https://github.com/abz2much/anker-eufy-security/commit/597d1d701a3069c183cfe53a2068c5f9df42a346))


### Bug Fixes

* **devices:** an E340 behind a HomeBase 3 reads its volumes on 1230 and 1708 ([2b16f59](https://github.com/abz2much/anker-eufy-security/commit/2b16f59463d6b33d53416f103c193b2aba8561db))
* **devices:** drop the blank enum choice in eufy's data ([cf5ae4f](https://github.com/abz2much/anker-eufy-security/commit/cf5ae4f6199baf77becc1fe4085c581b44169cf3))

## [0.1.10](https://github.com/abz2much/anker-eufy-security/compare/v0.1.9...v0.1.10) (2026-11-29)


### Features

* **devices:** library additions to model data; an Entry Sensor T8900's tamper ([1e55151](https://github.com/abz2much/anker-eufy-security/commit/1e5515131001f8d5736e76ad0a6f6a7ef56cb259))
* **station:** talkback and quick replies at an E340 doorbell ([9693a13](https://github.com/abz2much/anker-eufy-security/commit/9693a137327f6c493b83763ee1f109c1a27b7758))


### Bug Fixes

* **client:** ask again for a push picture the cloud has not published yet ([d85ffb3](https://github.com/abz2much/anker-eufy-security/commit/d85ffb315d79fcf94b75f600a4ae39182e6c7c7b))

## [0.1.9](https://github.com/abz2much/anker-eufy-security/compare/v0.1.8...v0.1.9) (2026-11-29)


### Features

* **client:** keep each account model's thing description from the start-up scan ([#22](https://github.com/abz2much/anker-eufy-security/issues/22)) ([abd5123](https://github.com/abz2much/anker-eufy-security/commit/abd5123c697abfa01070de2f91fc1e709c749d1e))

## [0.1.8](https://github.com/abz2much/anker-eufy-security/compare/v0.1.7...v0.1.8) (2026-11-29)


### Features

* **events:** name a doorbell's family, loitering, radar and away events ([b8b728e](https://github.com/abz2much/anker-eufy-security/commit/b8b728eee475bff7cc49ea86ca0cccc2535782be))
* **station:** keep the RTSP URL a camera pushes once it publishes ([a8457ee](https://github.com/abz2much/anker-eufy-security/commit/a8457ee13a1d152284d74073e23612e764fad25d))


### Bug Fixes

* **p2p:** ask for a 4 MiB receive buffer so a keyframe burst is not dropped ([03b1b2b](https://github.com/abz2much/anker-eufy-security/commit/03b1b2b9b5a89ed4a1f4238cad9280efb5a962e9))

## [0.1.7](https://github.com/abz2much/anker-eufy-security/compare/v0.1.6...v0.1.7) (2026-11-29)


### Features

* **media:** decode end-to-end encrypted recordings under the owner's cloud cipher ([c2e3665](https://github.com/abz2much/anker-eufy-security/commit/c2e36659bc450f498539cca412425d54359ff0c7))
* **station:** find the recording of a detection that names none ([c77551f](https://github.com/abz2much/anker-eufy-security/commit/c77551f7fb89a438e43fcae138e93b53794a5393))


### Bug Fixes

* **media:** refuse version-9 recordings as the PIN key; stop a wrong-key unwrap passing as a key string ([b5e3955](https://github.com/abz2much/anker-eufy-security/commit/b5e39555c6170f1c760e6e25e1c0ac6d203beb7e))
* **station:** group storage_ok by the station model's SD status table ([0eb6e41](https://github.com/abz2much/anker-eufy-security/commit/0eb6e41f2b874f576c8f50069cf363a055c2614d))

## [0.1.6](https://github.com/abz2much/anker-eufy-security/compare/v0.1.5...v0.1.6) (2026-11-29)


### Features

* **cloud:** account check before each login; SHA-256 password on sha2 ([bc9f88f](https://github.com/abz2much/anker-eufy-security/commit/bc9f88fcc5c7c2ed8ab3a098433ce308ba17d71a))


### Bug Fixes

* **devices:** a battery level only where the thing description declares one ([5e8cbba](https://github.com/abz2much/anker-eufy-security/commit/5e8cbbaa2d37da3018485a8357eb441503aefdcb))
* **logging:** treat a key ending in a coordinate word as a location key ([18ad1d2](https://github.com/abz2much/anker-eufy-security/commit/18ad1d20bb3549fd4db6197b436bd2e311eabdba))
* parse every device, cloud and broker JSON text with the depth bound ([6c6274a](https://github.com/abz2much/anker-eufy-security/commit/6c6274adf6822adbfbd2bdb703e7fefe2dd26564))

## [0.1.5](https://github.com/abz2much/anker-eufy-security/compare/v0.1.4...v0.1.5) (2026-11-29)


### Features

* sound the HomeBase siren for any length up to 180 s ([#14](https://github.com/abz2much/anker-eufy-security/issues/14)) ([c7eeefe](https://github.com/abz2much/anker-eufy-security/commit/c7eeefe60465a62a7f453e09e7d46fb494875893))

## [0.1.4](https://github.com/abz2much/anker-eufy-security/compare/v0.1.3...v0.1.4) (2026-11-29)


### Features

* **testing:** FakeCloud answers a login with eufy's captcha ([#12](https://github.com/abz2much/anker-eufy-security/issues/12)) ([5924535](https://github.com/abz2much/anker-eufy-security/commit/5924535542be72e932dd882c20b732b3a9166c2f))

## [0.1.3](https://github.com/abz2much/anker-eufy-security/compare/v0.1.2...v0.1.3) (2026-11-27)


### Features

* **station:** read a device's battery health (param 1198) whatever its model data says ([#10](https://github.com/abz2much/anker-eufy-security/issues/10)) ([e3902e1](https://github.com/abz2much/anker-eufy-security/commit/e3902e18ba886564ba028972c29cbfb85af0c151))

## [0.1.2](https://github.com/abz2much/anker-eufy-security/compare/v0.1.1...v0.1.2) (2026-11-27)


### Features

* **client:** check firmware per device, one device's error never stops the rest ([#8](https://github.com/abz2much/anker-eufy-security/issues/8)) ([eb1ee0a](https://github.com/abz2much/anker-eufy-security/commit/eb1ee0a4d661becaa75e17d88bfc7e918ee4c251))

## [0.1.1](https://github.com/abz2much/anker-eufy-security/compare/v0.1.0...v0.1.1) (2026-11-26)


### Bug Fixes

* **events:** keep a doorbell press apart from a detection with its unique_id ([#6](https://github.com/abz2much/anker-eufy-security/issues/6)) ([830a3e5](https://github.com/abz2much/anker-eufy-security/commit/830a3e529461e6d143f62b8e9aed9bedd0fc1b31))

## 0.1.0 (2026-11-26)


### Features

* publish as anker-eufy-security (import anker_eufy_security), based on eufy-home-security v0.4.19 ([5ae3b98](https://github.com/abz2much/anker-eufy-security/commit/5ae3b98bf4d59b6e8135ef53a1f8edc0308612f2))


### Bug Fixes

* **events:** every doorbell press is its own occurrence: a press in a detection's session, or a second press seconds later, is no longer dropped ([5ae3b98](https://github.com/abz2much/anker-eufy-security/commit/5ae3b98bf4d59b6e8135ef53a1f8edc0308612f2))
* **scripts:** the rename script moves ported files into the package one by one ([5ae3b98](https://github.com/abz2much/anker-eufy-security/commit/5ae3b98bf4d59b6e8135ef53a1f8edc0308612f2))

## [eufy-home-security v0.4.19](https://github.com/alaraun/python-eufy-home-security/blob/v0.4.19/CHANGELOG.md)

This project is based on Alar Aun's eufy-home-security v0.4.19 (MIT). That project's
changelog holds the history before 0.1.0.
