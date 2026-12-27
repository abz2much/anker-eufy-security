# Changelog

All notable changes to this project. The project follows
[Semantic Versioning](https://semver.org/); before 1.0, a minor release may change the
API. release-please writes the entries from the conventional commits.

## [0.4.1](https://github.com/abz2much/anker-eufy-security/compare/v0.4.0...v0.4.1) (2026-12-27)


### Features

* **devices:** eufy app 6.1.61's talkback table ([#103](https://github.com/abz2much/anker-eufy-security/issues/103)) ([89095ca](https://github.com/abz2much/anker-eufy-security/commit/89095cab67a0f7927e62b1136391b0b2272bcc72))

## [0.4.0](https://github.com/abz2much/anker-eufy-security/compare/v0.3.1...v0.4.0) (2026-12-27)


### ⚠ BREAKING CHANGES

* **devices:** ModeTableStorage.HB3_TABLES is removed; no model uses it any more. A HomeBase 3 is ACTION_PARAMS below firmware 4.4.5.0 and PRO_ALARM from it (mode_table_storage takes firmware=). 1157-1161 stay a read fallback.

### Features

* **devices:** eufy app 6.1.61's live open and stop ([#100](https://github.com/abz2much/anker-eufy-security/issues/100)) ([188a581](https://github.com/abz2much/anker-eufy-security/commit/188a581ce3e3a515f65b45b11a8ad39667c35331))


### Bug Fixes

* **devices:** follow the HomeBase 3 firmware from 4.4.5.0 ([#101](https://github.com/abz2much/anker-eufy-security/issues/101)) ([c908270](https://github.com/abz2much/anker-eufy-security/commit/c908270b0b52958b313823e988bd98fcfb3f60b0))
* **p2p:** an arm no longer takes the last arm's late result as its own ([#102](https://github.com/abz2much/anker-eufy-security/issues/102)) ([8384e82](https://github.com/abz2much/anker-eufy-security/commit/8384e8295844da43f25a13c281185d53b8ef86e2))
* **station:** a siren test that ends before its start is answered no longer stays on ([8384e82](https://github.com/abz2much/anker-eufy-security/commit/8384e8295844da43f25a13c281185d53b8ef86e2))


### Documentation

* the 6.1.61 model count and the NVR E50 name ([#98](https://github.com/abz2much/anker-eufy-security/issues/98)) ([256f5a4](https://github.com/abz2much/anker-eufy-security/commit/256f5a4ef2bc17b81c6c2582dd62c7f4a1b07e3e))

## [0.3.1](https://github.com/abz2much/anker-eufy-security/compare/v0.3.0...v0.3.1) (2026-12-26)


### Features

* **devices:** eufy's current device alarm, quick response and model name tables ([#97](https://github.com/abz2much/anker-eufy-security/issues/97)) ([9a93e6a](https://github.com/abz2much/anker-eufy-security/commit/9a93e6accf000ea1e41cfdc5be568c8a2c5e7630))
* **devices:** move the model data to eufy app 6.1.61 ([#95](https://github.com/abz2much/anker-eufy-security/issues/95)) ([2689ac8](https://github.com/abz2much/anker-eufy-security/commit/2689ac84d417d9bd2b390c2799e5a092544253aa))

## [0.3.0](https://github.com/abz2much/anker-eufy-security/compare/v0.2.16...v0.3.0) (2026-12-26)


### ⚠ BREAKING CHANGES

* **devices:** settings released in v0.2.16 for these models are retired again (scripts/data/retired_keys.json): T8174 hb_connect_nas_switch; T8180 daily_highlight_switch; T8200, T8201 and T8201X battery_value, change_wifi_is_support, device_indoor_chime_switch, setting_model_config, notification_ai_doorbell_pressed_switch, notification_ai_motion_switch, led_at_night_on_off, change_wifi_is_check_same_lan and change_wifi_is_press_sync; T8200X battery_value, change_wifi_is_support, device_indoor_chime_switch and setting_model_config; T8203 device_agree_face_recognition_switch, device_chime_type, device_existing_chime_time, device_indoor_chime_switch, device_packages_live_check_switch, device_ring_auto_response, led_on_off, nightvision_type, notification_ai_doorbell_pressed_switch, notification_ai_motion_switch and setting_model_config; T8213 player_model_config and set_ignore_object; T85M1 detection_loitering_detection_length, detection_loitering_detection_range, is_support_after_unlocking_set_cus_model, is_support_cloud_storage and smart_lock_after_unlocking_set_cus_model; T8L60 alexa_ods_switch, alexa_snapshot_switch, device_longrange_charging_port_status, device_storage_type__v2, device_storage_type__v3, hb_connect_nas_switch, home_card_show_video_playback, is_support_local_storage and is_support_nas_storage; T8W11C device_storage_type__v2, hb_connect_nas_storage_type, hb_connect_nas_switch and preset_positions_calibrate_time. Back as in v0.2.15: T8170E device_storage_type__v3; T8174 and T8L60 nas_select_video_type; T8180 hb_connect_nas_storage_type and nas_select_video_type; T8200 and T8201 led_on_off; T8200X device_power_supply_mode; T8201X device_power_supply_mode and led_on_off; T8203 device_packages_live_check_swich; T85M1 nightvision_type, smart_lock_rain_mode_switch, motion_detection_leaving_detection_reactions and motion_detection_leaving_detection_switch.

### Bug Fixes

* **devices:** hold back the models whose existing writes changed ([#89](https://github.com/abz2much/anker-eufy-security/issues/89)) ([f8c0491](https://github.com/abz2much/anker-eufy-security/commit/f8c04916889be29d94a4e2c719936109f5693d60))

## [0.2.16](https://github.com/abz2much/anker-eufy-security/compare/v0.2.15...v0.2.16) (2026-12-26)


### Features

* **devices:** regenerate the model data from eufy's data of 26 December: settings added on 13 models, writable notification and recording settings on the T8200, T8200X, T8201 and T8201X doorbells, T8170E charge mode read-only, T8200 battery level ([fb2aeb0](https://github.com/abz2much/anker-eufy-security/commit/fb2aeb0d356cd72153f49003748d52ff009fe732))
* **devices:** retire settings eufy's data no longer declares: T8170E device_storage_type__v3; T8174, T8180 and T8L60 nas_select_video_type; T8180 hb_connect_nas_storage_type; T8200, T8201 and T8201X led_on_off; T8200X and T8201X device_power_supply_mode; T8203 device_packages_live_check_swich (now device_packages_live_check_switch); T85M1 nightvision_type, smart_lock_rain_mode_switch, motion_detection_leaving_detection_reactions and motion_detection_leaving_detection_switch ([fb2aeb0](https://github.com/abz2much/anker-eufy-security/commit/fb2aeb0d356cd72153f49003748d52ff009fe732))

## [0.2.15](https://github.com/abz2much/anker-eufy-security/compare/v0.2.14...v0.2.15) (2026-12-26)


### Features

* **station:** `Station.async_device_zone()` gives the time zone a station's clock follows, and the recording listings take `zone=` to count days in it (upstream [#382](https://github.com/abz2much/anker-eufy-security/issues/382), [#393](https://github.com/abz2much/anker-eufy-security/issues/393)) ([535300a](https://github.com/abz2much/anker-eufy-security/commit/535300a22313ac5cefbffb4ec84c5cb9c34b4c48))


### Bug Fixes

* **garage:** read the door before an open or close; a failed read raises `DoorStateReadError` with nothing sent (upstream [#379](https://github.com/abz2much/anker-eufy-security/issues/379), [#381](https://github.com/abz2much/anker-eufy-security/issues/381)) ([535300a](https://github.com/abz2much/anker-eufy-security/commit/535300a22313ac5cefbffb4ec84c5cb9c34b4c48))

## [0.2.14](https://github.com/abz2much/anker-eufy-security/compare/v0.2.13...v0.2.14) (2026-12-23)


### Features

* regenerate 49 model files whose existing commands stay the same ([#81](https://github.com/abz2much/anker-eufy-security/issues/81)) ([cd93a42](https://github.com/abz2much/anker-eufy-security/commit/cd93a4244f589578b23865de3b270ccf106125a6))


### Bug Fixes

* **scripts:** fetch thing models in groups of 36 ([#74](https://github.com/abz2much/anker-eufy-security/issues/74)) ([42c9e19](https://github.com/abz2much/anker-eufy-security/commit/42c9e194783e00f1a9eea216d45f94ea8c2bcdfb))

## [0.2.13](https://github.com/abz2much/anker-eufy-security/compare/v0.2.12...v0.2.13) (2026-12-23)


### Bug Fixes

* **devices:** read package switches and the delivery guard as the device stores them ([#72](https://github.com/abz2much/anker-eufy-security/issues/72)) ([20569a5](https://github.com/abz2much/anker-eufy-security/commit/20569a5ce2d3c356f65155a2dedd324b2219a62b))

## [0.2.12](https://github.com/abz2much/anker-eufy-security/compare/v0.2.11...v0.2.12) (2026-12-22)


### Bug Fixes

* **logging:** mask pairing codes, licences and more ids in debug logs (upstream [#370](https://github.com/abz2much/anker-eufy-security/issues/370)) ([#66](https://github.com/abz2much/anker-eufy-security/issues/66)) ([b1c01aa](https://github.com/abz2much/anker-eufy-security/commit/b1c01aa6dc500c4b54a760a33cbb7639300deb8b))

## [0.2.11](https://github.com/abz2much/anker-eufy-security/compare/v0.2.10...v0.2.11) (2026-12-19)


### Features

* **live:** live opens behind every station kind the eufy app streams over P2P (upstream [#353](https://github.com/abz2much/anker-eufy-security/issues/353)) ([53cdc89](https://github.com/abz2much/anker-eufy-security/commit/53cdc89cdf6bb95395094ef1b87bd41644e6417c))

## [0.2.10](https://github.com/abz2much/anker-eufy-security/compare/v0.2.9...v0.2.10) (2026-12-19)


### Features

* **broadcast:** on_stream_closed hook and talkback by capability ([4b967d1](https://github.com/abz2much/anker-eufy-security/commit/4b967d14ec5a5f756981a4b5a7dcf97d0a9e36b6))
* **talkback:** half-duplex push-to-talk talkback over P2P ([b92e71d](https://github.com/abz2much/anker-eufy-security/commit/b92e71d7b078a05c7436df153c55ae6c806f7d36))


### Bug Fixes

* **broadcast:** end a released viewer that reads slowly ([eab2fb3](https://github.com/abz2much/anker-eufy-security/commit/eab2fb3493b658b445855ac6a758bae89288dd20))
* **broadcast:** keep a viewer that joins while the camera closes ([8798061](https://github.com/abz2much/anker-eufy-security/commit/8798061afdc050dbbef108775285d9a547053078))

## [0.2.9](https://github.com/abz2much/anker-eufy-security/compare/v0.2.8...v0.2.9) (2026-12-19)


### Bug Fixes

* **build:** build with uv_build 0.14 so the sdist uses pax tar headers ([df3e5cb](https://github.com/abz2much/anker-eufy-security/commit/df3e5cba0f1044f090d9206403e80f66f6bd2cfa))

## [0.2.8](https://github.com/abz2much/anker-eufy-security/compare/v0.2.7...v0.2.8) (2026-12-19)


### Features

* **cloud:** answer a captcha under its key identity; async_new_captcha ([7cbc2fb](https://github.com/abz2much/anker-eufy-security/commit/7cbc2fbf238fef9f6314ab164f41fdf6f77f5b34))
* **history:** share a day's walk between requests that arrive while it starts ([2f599db](https://github.com/abz2much/anker-eufy-security/commit/2f599db0b22002c413fea5954d31a3eaf8fb871d))


### Bug Fixes

* **activity:** hold camera activity baselines across zero counter readings ([7ec79c1](https://github.com/abz2much/anker-eufy-security/commit/7ec79c1bdf3893296e49784f3a9bd1d51a9f9ea4))
* **cloud:** keep captcha pictures and ids out of the log; resend after re-key ([a70e118](https://github.com/abz2much/anker-eufy-security/commit/a70e1186e67454217d5c43f728255288a65f2c21))

## [0.2.7](https://github.com/abz2much/anker-eufy-security/compare/v0.2.6...v0.2.7) (2026-12-12)


### Features

* **devices:** a doorbell's MiniBase Chimes as one typed descriptor per chime ([5759b31](https://github.com/abz2much/anker-eufy-security/commit/5759b31268d3bf0a1288e4ef6a0258c1c8e0a108))
* **devices:** bare 1003 live view for the standalone T8203 and every product whose handler opens that way ([bca8df0](https://github.com/abz2much/anker-eufy-security/commit/bca8df0d890373e62b202e57e2f89036a9c45bce))
* **devices:** generate a per-product talkback table and add Station.talkback_support ([53fe797](https://github.com/abz2much/anker-eufy-security/commit/53fe797f0c1c610a2fbabead8d074d38bf04a4cd))
* **devices:** live view for the T8420 Floodlight Cam ([c689563](https://github.com/abz2much/anker-eufy-security/commit/c6895630c200bbb1d4be2e9e7ab94b4f9179e021))
* **devices:** send the live player's view mode in the live open ([69f39ab](https://github.com/abz2much/anker-eufy-security/commit/69f39ab44dabc6c241b95f3f595d30ac460fa825))
* **history:** refuse local history on stations the app never asks for it ([b37a01a](https://github.com/abz2much/anker-eufy-security/commit/b37a01a9bae2f9634ef5fd121d8fd2e6859afbf3))
* **p2p:** a station open stops with the handler's stop behind every station ([31a622c](https://github.com/abz2much/anker-eufy-security/commit/31a622cbfaede9c191a28a96302f6a8ce55a1ec0))
* **p2p:** full-duplex P2P talkback on the live view ([8e906a2](https://github.com/abz2much/anker-eufy-security/commit/8e906a2ddf49287c000a3638176031279f099dfd))
* **p2p:** on a rejected ECIES key, name the held cipher whose key opens the station's reply ([cbeac79](https://github.com/abz2much/anker-eufy-security/commit/cbeac79df112ec90c57c9f95ea9a5e9255848448))
* **p2p:** recording play and download can go on past a video-codec change as clip sections ([bffa66d](https://github.com/abz2much/anker-eufy-security/commit/bffa66df194828967a58fde4c88568189fbac958))
* **ptz:** say up front whether a zoom is refused, and why ([30b4cbb](https://github.com/abz2much/anker-eufy-security/commit/30b4cbbe6bf5fb3090bb7a50b43145903d1d2c01))
* **ptz:** zoom in dual view where the eufy app's data allows it ([c7b4694](https://github.com/abz2much/anker-eufy-security/commit/c7b4694d1cf3223c7565f1b4fc7aaff4b0997094))
* **station:** log the nearest row's end when a detection's recording is not listed ([5a86a76](https://github.com/abz2much/anker-eufy-security/commit/5a86a767efdaf1b46cdaa295395c6ceeff298f83))


### Bug Fixes

* **history:** pick a camera's history rows from station-wide pages, as the eufy app does ([7b7eb59](https://github.com/abz2much/anker-eufy-security/commit/7b7eb59fa845e97d80e1e69d03d2341fae6bf030))
* **p2p:** read a CONN_INIT reply at any length, as the eufy app does ([2b17cd0](https://github.com/abz2much/anker-eufy-security/commit/2b17cd0935e7c500fd9ca3833d5c8a93f94f17d3))
* **push:** deliver baby-care and pet pushes ([6552174](https://github.com/abz2much/anker-eufy-security/commit/655217440a91221a97052fe2c53928b4d815e9f9))
* **station:** re-read presets on the image stream, before its stop ([93e0b07](https://github.com/abz2much/anker-eufy-security/commit/93e0b072d0c0c5ab886764c90fb80139f45a0c38))
* **station:** refuse a PIN-key recording's trigger frame before sending ([a7f4d1a](https://github.com/abz2much/anker-eufy-security/commit/a7f4d1a6bab96c6ce0f2f1310e46dad2022ead0d))
* **station:** talkback is UNKNOWN when the cloud reports no channel ([338dca3](https://github.com/abz2much/anker-eufy-security/commit/338dca313f2de54ebe84e1bac8104c06e258eea4))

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
