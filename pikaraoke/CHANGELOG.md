# Changelog

## [2.0.0](https://github.com/vicwomg/pikaraoke/compare/1.23.0...2.0.0) (2027-01-01)


### ⚠ BREAKING CHANGES

* hide the URL and the QR code separately ([#962](https://github.com/vicwomg/pikaraoke/issues/962))
* move every JSON route under /api ([#917](https://github.com/vicwomg/pikaraoke/issues/917))

### Features

* accept a directory of background videos ([#903](https://github.com/vicwomg/pikaraoke/issues/903)) ([5106696](https://github.com/vicwomg/pikaraoke/commit/510669610044eb099af022ace52859ceb6006f93))
* add --enable-fair-queue, regroup --disable-score ([#963](https://github.com/vicwomg/pikaraoke/issues/963)) ([786186f](https://github.com/vicwomg/pikaraoke/commit/786186fadcb2ef2563b23895b19e58d409d6cc51))
* add singer monogram avatars ([#1098](https://github.com/vicwomg/pikaraoke/issues/1098)) ([824a2b7](https://github.com/vicwomg/pikaraoke/commit/824a2b7f94f86169a185b38f15f4f783e367fac8))
* admin alert system ([#1023](https://github.com/vicwomg/pikaraoke/issues/1023)) ([166890b](https://github.com/vicwomg/pikaraoke/commit/166890b7d44b028b705424b207098d7156262c18))
* admin Singers page with merge and delete ([#1061](https://github.com/vicwomg/pikaraoke/issues/1061)) ([4c2165a](https://github.com/vicwomg/pikaraoke/commit/4c2165a91c9a38fa2e3ecb5fb0e2c0f321456dd3))
* allow a single or randomized bg music track and associated bug fixes ([#902](https://github.com/vicwomg/pikaraoke/issues/902)) ([dec8b9c](https://github.com/vicwomg/pikaraoke/commit/dec8b9c09afb0add434bcdfc69f93e02eac2e6b5))
* allow admin to upload local karaoke files from Add New ([#1057](https://github.com/vicwomg/pikaraoke/issues/1057)) ([db48790](https://github.com/vicwomg/pikaraoke/commit/db48790ad1ecbad521f8013a5b48fda8ad7b65c1))
* auto-rename new downloads on a confident iTunes match ([#1120](https://github.com/vicwomg/pikaraoke/issues/1120)) ([0fbcfee](https://github.com/vicwomg/pikaraoke/commit/0fbcfee8610201d01d11e02d687fbd4a8feb98a4))
* back up and restore the database ([#1095](https://github.com/vicwomg/pikaraoke/issues/1095)) ([b7a39a7](https://github.com/vicwomg/pikaraoke/commit/b7a39a705310df8a6e612de831580af84aa1588c))
* copy the system info in one click ([#934](https://github.com/vicwomg/pikaraoke/issues/934)) ([62a7044](https://github.com/vicwomg/pikaraoke/commit/62a704469c4e51cd0ffaf2b8c073b56ab3d9289f))
* count a near-finished song as sung ([#1093](https://github.com/vicwomg/pikaraoke/issues/1093)) ([29155f2](https://github.com/vicwomg/pikaraoke/commit/29155f2ae273b90412448700eb3df4e5dcda4b87))
* custom media backgrounds behind CDG lyrics ([#1105](https://github.com/vicwomg/pikaraoke/issues/1105)) ([308e477](https://github.com/vicwomg/pikaraoke/commit/308e477522bb9b0f7fccc83ee9bc27c51467d9b0))
* erase a singer's plays on delete ([#1064](https://github.com/vicwomg/pikaraoke/issues/1064)) ([df1d930](https://github.com/vicwomg/pikaraoke/commit/df1d9302c24aff0d50d0fbaf866e5d5d243a80b4))
* favourites, backed by a singers table ([#1030](https://github.com/vicwomg/pikaraoke/issues/1030)) ([cf20fdf](https://github.com/vicwomg/pikaraoke/commit/cf20fdffd8edad0fb35af127c2457f81f88f58b2))
* fill song duration on play, download, queue ([#1056](https://github.com/vicwomg/pikaraoke/issues/1056)) ([b74015c](https://github.com/vicwomg/pikaraoke/commit/b74015c00f4cfa30bf0937c2cfa03883d5d42f9f))
* hide the URL and the QR code separately ([#962](https://github.com/vicwomg/pikaraoke/issues/962)) ([359ddf6](https://github.com/vicwomg/pikaraoke/commit/359ddf6c0f77e683c6ecb8e1bbef122e4b1fcb65))
* let a singer lock their name with a password ([#1101](https://github.com/vicwomg/pikaraoke/issues/1101)) ([ec93ad8](https://github.com/vicwomg/pikaraoke/commit/ec93ad893fbe25ffdb896f7cc92ba271d7a5b6b6))
* let a singer pick their own language ([#1125](https://github.com/vicwomg/pikaraoke/issues/1125)) ([f64a55d](https://github.com/vicwomg/pikaraoke/commit/f64a55de748e931f4afb1dc1eb80ff98b0b283db))
* let a singer start and key their own song ([#1102](https://github.com/vicwomg/pikaraoke/issues/1102)) ([8586eb1](https://github.com/vicwomg/pikaraoke/commit/8586eb1fa878ca1a9f799295883d3d732cb07276))
* make splash scaling a preference ([#956](https://github.com/vicwomg/pikaraoke/issues/956)) ([87618c2](https://github.com/vicwomg/pikaraoke/commit/87618c24e95e831fd4ed157ee9197194de26bcf3))
* name the JS runtime on the Info page ([#933](https://github.com/vicwomg/pikaraoke/issues/933)) ([4d849d5](https://github.com/vicwomg/pikaraoke/commit/4d849d5fe34e3f737a4d6a4bf50b77fac91ce925))
* name yourself from the navbar, in a dialog ([#1016](https://github.com/vicwomg/pikaraoke/issues/1016)) ([d8c8bbd](https://github.com/vicwomg/pikaraoke/commit/d8c8bbdb2095f260efe0254d0a1748756e2e44bd))
* offer the language picker when joining ([#1127](https://github.com/vicwomg/pikaraoke/issues/1127)) ([2fa2639](https://github.com/vicwomg/pikaraoke/commit/2fa2639ac40bbf25eaf35ff0681f38430686c0ae))
* pinyin-aware A-Z strip and sorting for Chinese songs ([#1087](https://github.com/vicwomg/pikaraoke/issues/1087)) ([a690afc](https://github.com/vicwomg/pikaraoke/commit/a690afcfe6344f5045c052a708f3237706bbc491))
* play CAVS .mcg karaoke graphics ([#946](https://github.com/vicwomg/pikaraoke/issues/946)) ([16921f3](https://github.com/vicwomg/pikaraoke/commit/16921f38190cbecba500bd2b121fdbcd1924cd6c))
* Raspberry Pi Wi-Fi setup and hotspot ([#1063](https://github.com/vicwomg/pikaraoke/issues/1063)) ([d242090](https://github.com/vicwomg/pikaraoke/commit/d2420900947ce41174c0bc8a2a7fbb07d5ed6c64))
* redesign the home screen as the entry point ([#1054](https://github.com/vicwomg/pikaraoke/issues/1054)) ([3e29ff9](https://github.com/vicwomg/pikaraoke/commit/3e29ff9033c0b0b6b6f30b9cdfc05dce314e9632))
* refuse every route not marked public ([#900](https://github.com/vicwomg/pikaraoke/issues/900)) ([3471d79](https://github.com/vicwomg/pikaraoke/commit/3471d792e4e6ef50c6e205df506984f0ec16a7bd))
* remember a singer's key per song ([#1078](https://github.com/vicwomg/pikaraoke/issues/1078)) ([c3f6293](https://github.com/vicwomg/pikaraoke/commit/c3f6293a0bf8d0d342adc6745175df011963605c))
* remember open settings and search panels ([#1112](https://github.com/vicwomg/pikaraoke/issues/1112)) ([aab5f54](https://github.com/vicwomg/pikaraoke/commit/aab5f54e7ea7dcb036d5330c660d5c7c88e42f85))
* reopen the last Songs listing on return ([#1118](https://github.com/vicwomg/pikaraoke/issues/1118)) ([dc522dc](https://github.com/vicwomg/pikaraoke/commit/dc522dc2cacaaeb083771c0dfd4b5b3a8a5b5624))
* schema v2 — migration machinery and the columns later features need ([#975](https://github.com/vicwomg/pikaraoke/issues/975)) ([4ba75f0](https://github.com/vicwomg/pikaraoke/commit/4ba75f089174d8d83189335cfff6935029539abc))
* self-service singer rename ([#1060](https://github.com/vicwomg/pikaraoke/issues/1060)) ([e3d4cb8](https://github.com/vicwomg/pikaraoke/commit/e3d4cb87be9c61673d8784d0129a8d1ee093577f))
* self-updating yt-dlp via managed binary ([#996](https://github.com/vicwomg/pikaraoke/issues/996)) ([4e6f529](https://github.com/vicwomg/pikaraoke/commit/4e6f529dfbc7f5a07b6387adb3a6fd96da11e6d1))
* set admin password during install ([#1070](https://github.com/vicwomg/pikaraoke/issues/1070)) ([53f911a](https://github.com/vicwomg/pikaraoke/commit/53f911a4514d95573aeb64269c8c39bc8fcfbd1b))
* throttle repeated admin login failures ([#978](https://github.com/vicwomg/pikaraoke/issues/978)) ([e4b734c](https://github.com/vicwomg/pikaraoke/commit/e4b734c4b3c5008dfc3ef47a88774f44391ef25d))
* toast when a key change is applied ([#1043](https://github.com/vicwomg/pikaraoke/issues/1043)) ([47cc7c8](https://github.com/vicwomg/pikaraoke/commit/47cc7c865b866dcd23d0e4f8d14cf2df30f43287))
* watch-along video on the home screen ([#1077](https://github.com/vicwomg/pikaraoke/issues/1077)) ([fe85f4a](https://github.com/vicwomg/pikaraoke/commit/fe85f4a82c90149e9db08b1715b9684f967953e1))


### Bug Fixes

* catch the watch-along video up faster ([#1131](https://github.com/vicwomg/pikaraoke/issues/1131)) ([4a7fb0a](https://github.com/vicwomg/pikaraoke/commit/4a7fb0a182273914e6b164bc87b76fd025a70290))
* complete and review the Traditional Chinese (Taiwan) translation ([#1071](https://github.com/vicwomg/pikaraoke/issues/1071)) ([41b0855](https://github.com/vicwomg/pikaraoke/commit/41b0855d4020f6fe29ac5f093ca7ab1e81daedb8))
* confine delete and rename to the library ([#1032](https://github.com/vicwomg/pikaraoke/issues/1032)) ([4379327](https://github.com/vicwomg/pikaraoke/commit/437932769e9e91fae2e16c17da98aa8024db74f2))
* correct the score-phrase labels on the Info page ([#958](https://github.com/vicwomg/pikaraoke/issues/958)) ([cf428e3](https://github.com/vicwomg/pikaraoke/commit/cf428e338adebed75e88db1fc2050047f974f763))
* cut HLS segments to the requested length ([#1107](https://github.com/vicwomg/pikaraoke/issues/1107)) ([4f44cf4](https://github.com/vicwomg/pikaraoke/commit/4f44cf4ecdaa2008e3e12660068231db0d1517df))
* decide start failures by transcode progress, not a blind deadline ([#987](https://github.com/vicwomg/pikaraoke/issues/987)) ([023c8cb](https://github.com/vicwomg/pikaraoke/commit/023c8cb08243106d667a98ad4b0125722ed558e2)), refs [#985](https://github.com/vicwomg/pikaraoke/issues/985)
* drop stale position beacon after a skip ([#1113](https://github.com/vicwomg/pikaraoke/issues/1113)) ([b322aca](https://github.com/vicwomg/pikaraoke/commit/b322aca2dc3cdc4a830a6142b0f1752422ce7da9))
* drop the server-side notification buffer ([#1004](https://github.com/vicwomg/pikaraoke/issues/1004)) ([569ad1b](https://github.com/vicwomg/pikaraoke/commit/569ad1b7c6b87df64b1b7e2dc50bb595764ad69e))
* elect the splash master by liveness, not first registration ([#984](https://github.com/vicwomg/pikaraoke/issues/984)) ([33e5ea3](https://github.com/vicwomg/pikaraoke/commit/33e5ea396317ffcb0fffd38ba6e7f3b1bcbb1751))
* end a song the server can see has finished ([#951](https://github.com/vicwomg/pikaraoke/issues/951)) ([6a83c98](https://github.com/vicwomg/pikaraoke/commit/6a83c989a9414d3b55edfd455a5428180583623d))
* fade the background out before a song starts ([#1084](https://github.com/vicwomg/pikaraoke/issues/1084)) ([7fbc530](https://github.com/vicwomg/pikaraoke/commit/7fbc530af84f0201def7997c8524ee49df6420cf))
* fix and unify Russian translation (native speaker review) ([#1136](https://github.com/vicwomg/pikaraoke/issues/1136)) ([b6e242f](https://github.com/vicwomg/pikaraoke/commit/b6e242f208aa3fdbd3868272f37eccccec2997d7))
* fold article placement into name matching ([#936](https://github.com/vicwomg/pikaraoke/issues/936)) ([c53061c](https://github.com/vicwomg/pikaraoke/commit/c53061cba1d27253626aa809adc82441c5e7d027))
* fold punctuation in the library filter ([#1048](https://github.com/vicwomg/pikaraoke/issues/1048)) ([02cb2ff](https://github.com/vicwomg/pikaraoke/commit/02cb2ff08aac38ed82ce724b6a2eefe3e14cc108))
* gate end_song on the master splash ([#993](https://github.com/vicwomg/pikaraoke/issues/993)) ([8e677c7](https://github.com/vicwomg/pikaraoke/commit/8e677c70d7e7dc32d74420fcb25c0d45bfe44285))
* gate the mic socket handlers on admin ([#929](https://github.com/vicwomg/pikaraoke/issues/929)) ([a2eb783](https://github.com/vicwomg/pikaraoke/commit/a2eb783c8f648954e35e56c88f6bdf54693fdcee))
* give the navbar burger all three bars ([#965](https://github.com/vicwomg/pikaraoke/issues/965)) ([e5b8b70](https://github.com/vicwomg/pikaraoke/commit/e5b8b70b2867779f25105edb696961c37c0ab2f5))
* guard a cleared ffmpeg process in mp4 stream ([#1034](https://github.com/vicwomg/pikaraoke/issues/1034)) ([5a9f3d8](https://github.com/vicwomg/pikaraoke/commit/5a9f3d8e11e0d48f54bbcc5b536a6f8457b0491b))
* handle suffix byte ranges in stream route ([#1033](https://github.com/vicwomg/pikaraoke/issues/1033)) ([b77b208](https://github.com/vicwomg/pikaraoke/commit/b77b208c5a234487289ad21d76673c0dec22b1b1))
* hold the admin to the singer-name rules ([#1130](https://github.com/vicwomg/pikaraoke/issues/1130)) ([8ce5d89](https://github.com/vicwomg/pikaraoke/commit/8ce5d8902ebb3e06eeb46ede00b6918e33d36eac))
* hold the last CDG frame so video is not shorter than audio ([#945](https://github.com/vicwomg/pikaraoke/issues/945)) ([1b5a04d](https://github.com/vicwomg/pikaraoke/commit/1b5a04d601c9eebf9f41100d31a974009b4a9afe))
* ignore playback events reported for an already-ended song ([#950](https://github.com/vicwomg/pikaraoke/issues/950)) ([fd7f095](https://github.com/vicwomg/pikaraoke/commit/fd7f095f1b02176364951c78852b443dc8ea5c54))
* improve splash overlay and clock legibility ([#1079](https://github.com/vicwomg/pikaraoke/issues/1079)) ([80026d0](https://github.com/vicwomg/pikaraoke/commit/80026d0ab0e9ca0398904a8c7023d8aaa8382c09))
* keep loopback an accepted socket.io origin when --url is set ([#944](https://github.com/vicwomg/pikaraoke/issues/944)) ([cd9eff9](https://github.com/vicwomg/pikaraoke/commit/cd9eff9c6e40b0c0bac4f54730d9396dc46c9711))
* keep the artist after an interior karaoke bracket ([#968](https://github.com/vicwomg/pikaraoke/issues/968)) ([65db6de](https://github.com/vicwomg/pikaraoke/commit/65db6de4584fcf876dab581f54606198db78051b))
* keep Wi-Fi page working on SPA revisit ([#1099](https://github.com/vicwomg/pikaraoke/issues/1099)) ([d4f15ca](https://github.com/vicwomg/pikaraoke/commit/d4f15cae7c2122ea677a5c50990791e3e24a7aaf))
* launch splash over loopback ([#1058](https://github.com/vicwomg/pikaraoke/issues/1058)) ([4144ac5](https://github.com/vicwomg/pikaraoke/commit/4144ac5cc39d38a908550435259c9928ae2f13cc))
* launch the splash correctly over SSH ([#1114](https://github.com/vicwomg/pikaraoke/issues/1114)) ([fd66641](https://github.com/vicwomg/pikaraoke/commit/fd66641be1348210faceaceb5c08292c380142f9))
* lazy package init so gevent patches first ([#1126](https://github.com/vicwomg/pikaraoke/issues/1126)) ([119699c](https://github.com/vicwomg/pikaraoke/commit/119699cf55949c7b5b644798c4c3906a64b1068f))
* leave an iTunes searchable name after tidying ([#937](https://github.com/vicwomg/pikaraoke/issues/937)) ([a9a9657](https://github.com/vicwomg/pikaraoke/commit/a9a96575655527be31fc749239ec50fee6173777))
* let shutdown and reboot run without root ([#949](https://github.com/vicwomg/pikaraoke/issues/949)) ([883bb16](https://github.com/vicwomg/pikaraoke/commit/883bb16a266f6ebe97ef1466d335bd5de8c648db))
* light the queue's cogs on hover like the rest ([#955](https://github.com/vicwomg/pikaraoke/issues/955)) ([c714dd1](https://github.com/vicwomg/pikaraoke/commit/c714dd1fc1c3a8ea09a632442544819b907a5c6c))
* log in under a URL base path ([#918](https://github.com/vicwomg/pikaraoke/issues/918)) ([533565e](https://github.com/vicwomg/pikaraoke/commit/533565efb19af9ec86b9b184c962fa32934b39c2))
* make Clear reset a letter jump or page ([#940](https://github.com/vicwomg/pikaraoke/issues/940)) ([ded036a](https://github.com/vicwomg/pikaraoke/commit/ded036aaa018c0e110ea1de6e1a75d4b4941af8f))
* make the score-phrase placeholders legible ([cd92068](https://github.com/vicwomg/pikaraoke/commit/cd92068e7ea0a7e667b2e426318fffd8b11e3a2d))
* make the score-phrase placeholders legible ([#953](https://github.com/vicwomg/pikaraoke/issues/953)) ([cd92068](https://github.com/vicwomg/pikaraoke/commit/cd92068e7ea0a7e667b2e426318fffd8b11e3a2d))
* normalize drive casing in the JS test runner ([#1085](https://github.com/vicwomg/pikaraoke/issues/1085)) ([db4237a](https://github.com/vicwomg/pikaraoke/commit/db4237ac798fa79c3d1308673440073cf69a70df))
* pin Alpine stable and use node in Docker ([#995](https://github.com/vicwomg/pikaraoke/issues/995)) ([85c076c](https://github.com/vicwomg/pikaraoke/commit/85c076c5c686d5a3c8ecc95afccb18ef358ff067))
* quote the appended karaoke search term ([#941](https://github.com/vicwomg/pikaraoke/issues/941)) ([6595361](https://github.com/vicwomg/pikaraoke/commit/6595361aefdca995998f2de3b68b1f0086fe3148))
* reconnect home socket without replacing it ([#1006](https://github.com/vicwomg/pikaraoke/issues/1006)) ([9685539](https://github.com/vicwomg/pikaraoke/commit/9685539eec954d4a7cfaef50cb750530b59953b9))
* render CDG crisp client-side ([#1094](https://github.com/vicwomg/pikaraoke/issues/1094)) ([1a2c84c](https://github.com/vicwomg/pikaraoke/commit/1a2c84cb098a93c08b32501f91be1c09cbd8aedc))
* require an audio track in the download fallbacks ([#943](https://github.com/vicwomg/pikaraoke/issues/943)) ([75f44f1](https://github.com/vicwomg/pikaraoke/commit/75f44f139ae4190adbf66792075b0d7a1ba0474f))
* restore the server-side CDG scaling setting ([#1106](https://github.com/vicwomg/pikaraoke/issues/1106)) ([33c7cc3](https://github.com/vicwomg/pikaraoke/commit/33c7cc30db0f6fcdc0cdd984a5a9f78afbd895b7))
* resume a song a splash loads mid-way through ([#952](https://github.com/vicwomg/pikaraoke/issues/952)) ([16266ce](https://github.com/vicwomg/pikaraoke/commit/16266ceb85b87eda7c33feaf39c4929860c2b21a))
* retire the unplayable YouTube preview ([#1132](https://github.com/vicwomg/pikaraoke/issues/1132)) ([6d67048](https://github.com/vicwomg/pikaraoke/commit/6d6704808e5ac08c4b9b85d566ea6dd582809a36))
* reuse recorded duration to skip replay probe ([#1108](https://github.com/vicwomg/pikaraoke/issues/1108)) ([0e7f6d0](https://github.com/vicwomg/pikaraoke/commit/0e7f6d03e3c5141689e6b4bb570e0fa826d92ae9))
* round footless modal-card bottom corners ([#1035](https://github.com/vicwomg/pikaraoke/issues/1035)) ([193228a](https://github.com/vicwomg/pikaraoke/commit/193228afa73700906f18827798d1637c9e4d8856))
* scope sessions per room on a shared db ([#1104](https://github.com/vicwomg/pikaraoke/issues/1104)) ([f6b9177](https://github.com/vicwomg/pikaraoke/commit/f6b917796f4f2c8075cf2dbc8c5002ed417d916a))
* scope song cleanup to the ended stream ([#980](https://github.com/vicwomg/pikaraoke/issues/980)) ([2f660c8](https://github.com/vicwomg/pikaraoke/commit/2f660c8fc7bf87b94c5883487b8189991e75da3e))
* scope zipped-CDG extraction to the stream ([#983](https://github.com/vicwomg/pikaraoke/issues/983)) ([9f4ae0b](https://github.com/vicwomg/pikaraoke/commit/9f4ae0b6edb2cca7e39158d5729a88c8f3a1127d))
* **security:** address yt-dlp option injection, arbitrary enqueue, and stored XSS ([#1062](https://github.com/vicwomg/pikaraoke/issues/1062)) ([30b462b](https://github.com/vicwomg/pikaraoke/commit/30b462bf2371d5f65d07d063d0eb2a7e9bf083f2))
* self-host the Lato font for offline use ([#1100](https://github.com/vicwomg/pikaraoke/issues/1100)) ([174528d](https://github.com/vicwomg/pikaraoke/commit/174528d0250f832070a3e53dc39db06aaf63a880))
* show singer monogram on queue now-playing line ([#1103](https://github.com/vicwomg/pikaraoke/issues/1103)) ([879c3e5](https://github.com/vicwomg/pikaraoke/commit/879c3e5f34f4045b7c37ee9e3b2d19acb6e29532))
* show the starting song while it buffers ([#1110](https://github.com/vicwomg/pikaraoke/issues/1110)) ([ddd64e9](https://github.com/vicwomg/pikaraoke/commit/ddd64e9a21ffe40c63d05aca2104a6e981337041))
* skip the waiting song when autoplay is off ([#1047](https://github.com/vicwomg/pikaraoke/issues/1047)) ([8fe00ff](https://github.com/vicwomg/pikaraoke/commit/8fe00ffca82cb8ade24ff710a1fccb6c35ebbedc))
* stack notifications instead of one shared slot ([#1003](https://github.com/vicwomg/pikaraoke/issues/1003)) ([2f8bac5](https://github.com/vicwomg/pikaraoke/commit/2f8bac58a3f889164f3bb2abb08387d2e0cf8b77))
* stack overlapping splash notifications ([#1012](https://github.com/vicwomg/pikaraoke/issues/1012)) ([8dce2d6](https://github.com/vicwomg/pikaraoke/commit/8dce2d6cd609b84aaae6000870bd79026a37285b))
* stop a skip fade tearing down the next song ([#1117](https://github.com/vicwomg/pikaraoke/issues/1117)) ([5a150d2](https://github.com/vicwomg/pikaraoke/commit/5a150d28901b093cb15c228f9c3d723928eeed2a))
* stop player controls jolting between songs ([#1044](https://github.com/vicwomg/pikaraoke/issues/1044)) ([1a3f6d0](https://github.com/vicwomg/pikaraoke/commit/1a3f6d0d6c7264b6eb29816093bf47b6382775eb))
* stop rebuilding splash subtitles on every queue change ([#1050](https://github.com/vicwomg/pikaraoke/issues/1050)) ([c626ced](https://github.com/vicwomg/pikaraoke/commit/c626cedfd51138992b7831a1964fc993d555faa4))
* stop socket listeners stacking across pages ([#1005](https://github.com/vicwomg/pikaraoke/issues/1005)) ([79fbe22](https://github.com/vicwomg/pikaraoke/commit/79fbe22c6bfac7d3dd0ea080de4ea6e16716c9b4))
* stop splash timestamp flashing between songs ([#1049](https://github.com/vicwomg/pikaraoke/issues/1049)) ([fcbd000](https://github.com/vicwomg/pikaraoke/commit/fcbd000d00c70d72a71e145bab4df288af60d517))
* the batch renamer ignored the filename and the order setting ([#935](https://github.com/vicwomg/pikaraoke/issues/935)) ([1e4f39d](https://github.com/vicwomg/pikaraoke/commit/1e4f39d4292751a393496607b1ee6eb29e38f7a2))
* tidy backing-vocals and on-screen noise ([#967](https://github.com/vicwomg/pikaraoke/issues/967)) ([9bc447c](https://github.com/vicwomg/pikaraoke/commit/9bc447c10e1318da2e30eacecd016ca23e2dbf26))
* wrap notification text around close button ([#1042](https://github.com/vicwomg/pikaraoke/issues/1042)) ([c54300c](https://github.com/vicwomg/pikaraoke/commit/c54300cdcc0eed9f3247f7edd69cafc680f4729a))


### Performance Improvements

* skip the CDG duration re-probe on replay ([#1111](https://github.com/vicwomg/pikaraoke/issues/1111)) ([f046714](https://github.com/vicwomg/pikaraoke/commit/f0467149f0a59cc1c5224401726cb631bf90337c))
* use the path yt-dlp reports instead of scanning for it ([#969](https://github.com/vicwomg/pikaraoke/issues/969)) ([e89274d](https://github.com/vicwomg/pikaraoke/commit/e89274d9bb177103452ff289c551694812a29696))


### Documentation

* add a security policy ([#1002](https://github.com/vicwomg/pikaraoke/issues/1002)) ([6f7a194](https://github.com/vicwomg/pikaraoke/commit/6f7a194fd013eea4eca7453a23bce4906b2df409))
* add development guide ([#1001](https://github.com/vicwomg/pikaraoke/issues/1001)) ([3b0e46c](https://github.com/vicwomg/pikaraoke/commit/3b0e46cffb3694c66899ea810c9888e3e7f69de6))
* fix the readme images on PyPI ([#1072](https://github.com/vicwomg/pikaraoke/issues/1072)) ([33bdf7c](https://github.com/vicwomg/pikaraoke/commit/33bdf7c81d813da885a6529a59af925020a15ff8))


### Code Refactoring

* move every JSON route under /api ([#917](https://github.com/vicwomg/pikaraoke/issues/917)) ([86bac93](https://github.com/vicwomg/pikaraoke/commit/86bac934297169fbeb81cbdacfad06defec89237))

## [1.23.0](https://github.com/vicwomg/pikaraoke/compare/1.22.0...1.23.0) (2026-08-28)


### Features

* set the admin password without restarting ([#896](https://github.com/vicwomg/pikaraoke/issues/896)) ([6b3cae8](https://github.com/vicwomg/pikaraoke/commit/6b3cae8fd53d460271197f2ccff1c8b981519c48))


### Bug Fixes

* block background music path traversal ([#884](https://github.com/vicwomg/pikaraoke/issues/884)) ([c445870](https://github.com/vicwomg/pikaraoke/commit/c4458707a5c175969098aed653f7dbdc33377eb1))
* default download format ([#883](https://github.com/vicwomg/pikaraoke/issues/883)) ([780c55d](https://github.com/vicwomg/pikaraoke/commit/780c55d7b81f6c1e0bf984736489f52fb6e9fecc))
* give headings a consistent scale and a single owner ([#891](https://github.com/vicwomg/pikaraoke/issues/891)) ([8872a32](https://github.com/vicwomg/pikaraoke/commit/8872a32a7315fff205e077d6e95f4a6490f9d824))
* loosen exact pins so Dependabot can resolve ([#882](https://github.com/vicwomg/pikaraoke/issues/882)) ([ca26647](https://github.com/vicwomg/pikaraoke/commit/ca26647ae2e40788349c7565479265c31d4f5894))
* put the download bar on one honest scale ([#889](https://github.com/vicwomg/pikaraoke/issues/889)) ([1f315b8](https://github.com/vicwomg/pikaraoke/commit/1f315b8eadec679b746152a04768cfe1ca277285))
* rename a song to another case without refusing ([#905](https://github.com/vicwomg/pikaraoke/issues/905)) ([d088faa](https://github.com/vicwomg/pikaraoke/commit/d088faa5f8a01f3cf4945295287b233fae5256ae))
* require POST for the host-only routes that change state ([#886](https://github.com/vicwomg/pikaraoke/issues/886)) ([5af2de0](https://github.com/vicwomg/pikaraoke/commit/5af2de08c3686bdd973282f978abea721077c693))
* require POST for the playback control routes ([#895](https://github.com/vicwomg/pikaraoke/issues/895)) ([4bf9215](https://github.com/vicwomg/pikaraoke/commit/4bf921510e10b2bb8ccd9c251b13e7532bbc8060))
* resolve previews under the android client ([#910](https://github.com/vicwomg/pikaraoke/issues/910)) ([3d73fb5](https://github.com/vicwomg/pikaraoke/commit/3d73fb53c791152bfac915db56381dc4c7dd64a5))
* set SameSite and HttpOnly on the admin cookie ([#885](https://github.com/vicwomg/pikaraoke/issues/885)) ([cccd1ee](https://github.com/vicwomg/pikaraoke/commit/cccd1ee27f0927b7e85392a35170f0eb3067ffaf))
* stop a raced rename overwriting a song ([#907](https://github.com/vicwomg/pikaraoke/issues/907)) ([a7ca0b1](https://github.com/vicwomg/pikaraoke/commit/a7ca0b1f2ea13a68564e28c8c6dad49f286a119a))
* stop the batch renamer dropping YouTube ids ([#906](https://github.com/vicwomg/pikaraoke/issues/906)) ([4a525a1](https://github.com/vicwomg/pikaraoke/commit/4a525a13570a62aa14e6513aa4a5c3973ea53399))


### Performance Improvements

* read config.ini once, not on every get ([#901](https://github.com/vicwomg/pikaraoke/issues/901)) ([701c094](https://github.com/vicwomg/pikaraoke/commit/701c094c28de3618f74e13f54ca3560733b9ea28))


### Documentation

* fix the dead links in the README ([#897](https://github.com/vicwomg/pikaraoke/issues/897)) ([8901fdc](https://github.com/vicwomg/pikaraoke/commit/8901fdce07c267a975ed6dd862860af21736aa09))
* refresh the README screenshots and note session management ([#890](https://github.com/vicwomg/pikaraoke/issues/890)) ([f7d40e7](https://github.com/vicwomg/pikaraoke/commit/f7d40e7fd93776d4b06f5057cd504c31ad28c68f))

## [1.22.0](https://github.com/vicwomg/pikaraoke/compare/1.21.0...1.22.0) (2026-08-19)


### Features

* add keep awake toggle to the info page ([#862](https://github.com/vicwomg/pikaraoke/issues/862)) ([272ccc7](https://github.com/vicwomg/pikaraoke/commit/272ccc7fe95a53c2b7cf30d00672b82a3081d565))
* folder browsing ([#866](https://github.com/vicwomg/pikaraoke/issues/866)) ([eb08c30](https://github.com/vicwomg/pikaraoke/commit/eb08c30e5cf216012358995e1179d4988b49bd66))
* KJ mode for queuing on behalf of singers ([#857](https://github.com/vicwomg/pikaraoke/issues/857)) ([cced6f9](https://github.com/vicwomg/pikaraoke/commit/cced6f993659a851b27f999e27186fa5cb5fba3a))
* make iTunes scores out of 100 ([#872](https://github.com/vicwomg/pikaraoke/issues/872)) ([5631bb7](https://github.com/vicwomg/pikaraoke/commit/5631bb7dabeaa01824b18923e7ac9289104af090))
* rename song from queue and fix renaming bugs ([#865](https://github.com/vicwomg/pikaraoke/issues/865)) ([b74458b](https://github.com/vicwomg/pikaraoke/commit/b74458b8832ae25d73c027f1d1431bb7fa3c54d8))
* separate song library search from YouTube search ([#853](https://github.com/vicwomg/pikaraoke/issues/853)) ([20b18fc](https://github.com/vicwomg/pikaraoke/commit/20b18fcf0420c306a252c40350b0f6441f1c8968)), closes [#851](https://github.com/vicwomg/pikaraoke/issues/851) [#146](https://github.com/vicwomg/pikaraoke/issues/146)
* Session Management and Play History ([#845](https://github.com/vicwomg/pikaraoke/issues/845)) ([f494a4e](https://github.com/vicwomg/pikaraoke/commit/f494a4e1fc1105de56b5de1d0c8253cc63f5d14e))
* windows inno installer ([#859](https://github.com/vicwomg/pikaraoke/issues/859)) ([95da410](https://github.com/vicwomg/pikaraoke/commit/95da410355c3e41ffd99f7a69bc1649b855dc82e))


### Bug Fixes

* bracketed title suggestion score ([#876](https://github.com/vicwomg/pikaraoke/issues/876)) ([64eff7e](https://github.com/vicwomg/pikaraoke/commit/64eff7e9eb52d1464395dcfa54c25a7f02e3299d))
* direct download queue checkbox ([#850](https://github.com/vicwomg/pikaraoke/issues/850)) ([e947ca7](https://github.com/vicwomg/pikaraoke/commit/e947ca759f0481cdfc36461204764d7849cabed5)), closes [#824](https://github.com/vicwomg/pikaraoke/issues/824)
* drop buildkit cache mounts for legacy docker builders ([#855](https://github.com/vicwomg/pikaraoke/issues/855)) ([1c4d170](https://github.com/vicwomg/pikaraoke/commit/1c4d170e758fa6e8d009767a0468103c16ed1071))
* guarantee h264 for high quality downloads ([#868](https://github.com/vicwomg/pikaraoke/issues/868)) ([906694a](https://github.com/vicwomg/pikaraoke/commit/906694acae7aa01963ec30bb890fd133ec2bf350))
* queue songs with a POST rather than a GET link ([#879](https://github.com/vicwomg/pikaraoke/issues/879)) ([2e2ecbb](https://github.com/vicwomg/pikaraoke/commit/2e2ecbb474b9d05d35251dea059fa6063546546c))
* rank the fair queue by turns taken this session ([#873](https://github.com/vicwomg/pikaraoke/issues/873)) ([ccd3a59](https://github.com/vicwomg/pikaraoke/commit/ccd3a597aacb1c2e2de6303bb16447e0a877204c))
* replace deprecated -vsync with -fps_mode for ffmpeg 9.0 compatibility ([#861](https://github.com/vicwomg/pikaraoke/issues/861)) ([3d6f30d](https://github.com/vicwomg/pikaraoke/commit/3d6f30dc7368857212351c9ea9f66ecd70f16cb7))
* retry failed downloads without blocking the queue ([#869](https://github.com/vicwomg/pikaraoke/issues/869)) ([89d7ef9](https://github.com/vicwomg/pikaraoke/commit/89d7ef9f4e8b59196584daa5b8bcfda7ed5b59d1))
* session times display in UTC under docker ([#875](https://github.com/vicwomg/pikaraoke/issues/875)) ([ecf5a5e](https://github.com/vicwomg/pikaraoke/commit/ecf5a5eb3f13dba4e8e7740e2a5901f1915c8a59))
* sync uv.lock during release-please runs ([#852](https://github.com/vicwomg/pikaraoke/issues/852)) ([01b3179](https://github.com/vicwomg/pikaraoke/commit/01b3179c670b93fd6c8e285f5c5ec79ddc8476e3))
* verify preview stream URLs before handing them to the browser ([#864](https://github.com/vicwomg/pikaraoke/issues/864)) ([46ec7fe](https://github.com/vicwomg/pikaraoke/commit/46ec7fe125743f80f889d1143b0e5ae6faac696f))
* youtube preview hls manifest ([#860](https://github.com/vicwomg/pikaraoke/issues/860)) ([862048c](https://github.com/vicwomg/pikaraoke/commit/862048c95525c6271379252701adade8d73b589d))

## [1.21.0](https://github.com/vicwomg/pikaraoke/compare/1.20.0...1.21.0) (2026-07-21)


### Features

* add subpath support for reverse proxy deployments ([#819](https://github.com/vicwomg/pikaraoke/issues/819)) ([1a23c0a](https://github.com/vicwomg/pikaraoke/commit/1a23c0a10cc7376daf32d4d834b116bf21f7aa8a))
* CLI parameter to skip yt-dlp upgrade check ([#846](https://github.com/vicwomg/pikaraoke/issues/846)) ([3a07c76](https://github.com/vicwomg/pikaraoke/commit/3a07c7676f3c191760fea80d704a1e919bd5d00d))


### Bug Fixes

* annoying linting error ([#847](https://github.com/vicwomg/pikaraoke/issues/847)) ([ddd7dc5](https://github.com/vicwomg/pikaraoke/commit/ddd7dc5bf39786d3de0215fe64e050657bdf95e2))
* i18n inline js escaping ([#844](https://github.com/vicwomg/pikaraoke/issues/844)) ([b0dec6a](https://github.com/vicwomg/pikaraoke/commit/b0dec6a1df395b3df9f6a455b23f1879b8c732dc)), closes [#843](https://github.com/vicwomg/pikaraoke/issues/843)
* server 500 error for invalid password ([#841](https://github.com/vicwomg/pikaraoke/issues/841)) ([ef6cc37](https://github.com/vicwomg/pikaraoke/commit/ef6cc3756ed9e625fe575b75b052dc7ab5632832))

## [1.20.0](https://github.com/vicwomg/pikaraoke/compare/1.19.0...1.20.0) (2026-07-08)


### Features

* auto translate workflow and all missing translations rectified ([#803](https://github.com/vicwomg/pikaraoke/issues/803)) ([6618103](https://github.com/vicwomg/pikaraoke/commit/66181033988d3aeec39d9c8b7b0187a4de4fac3c))
* clean YouTube filenames for display and fix filename renaming to preserve YouTube provenance ([#794](https://github.com/vicwomg/pikaraoke/issues/794)) ([f71c14d](https://github.com/vicwomg/pikaraoke/commit/f71c14d68724caedc80373f6a641fe86aa25fb6f))
* experimental microphone passthrough ([#818](https://github.com/vicwomg/pikaraoke/issues/818)) ([390ade1](https://github.com/vicwomg/pikaraoke/commit/390ade1877a116ec7864335a548125815f34a97f)), closes [#242](https://github.com/vicwomg/pikaraoke/issues/242)
* keep awake headless ([#835](https://github.com/vicwomg/pikaraoke/issues/835)) ([46919d2](https://github.com/vicwomg/pikaraoke/commit/46919d2b2731595b5f08d8817b327620c2c6c09b))
* replace lastfm with itunes on song edit page and improve UI ([#804](https://github.com/vicwomg/pikaraoke/issues/804)) ([617a0f0](https://github.com/vicwomg/pikaraoke/commit/617a0f0569bd2852c00ffde25b12968f55a5f1ca))
* sqllite song database ([aa61b5a](https://github.com/vicwomg/pikaraoke/commit/aa61b5ac5a0e123d1bac4a80a408c54036c1d2ca))


### Bug Fixes

* add admin security around edit, delete and addrandom routes ([#802](https://github.com/vicwomg/pikaraoke/issues/802)) ([f28d9f6](https://github.com/vicwomg/pikaraoke/commit/f28d9f688ca3881738651dc640499c7840f6c6ba))
* move import requests to remove monkey patch warning ([#807](https://github.com/vicwomg/pikaraoke/issues/807)) ([e7bc348](https://github.com/vicwomg/pikaraoke/commit/e7bc348a61ca9db0d692bf24d294a164f9757757))
* preserve committed iOS IME text when submitting search ([#811](https://github.com/vicwomg/pikaraoke/issues/811)) ([f452997](https://github.com/vicwomg/pikaraoke/commit/f452997ccda5ff516fb28fd8a09c338cb58bb8ca)), closes [#810](https://github.com/vicwomg/pikaraoke/issues/810)
* prevent CJK characters from being stripped from YouTube filenames ([#806](https://github.com/vicwomg/pikaraoke/issues/806)) ([e0fbeab](https://github.com/vicwomg/pikaraoke/commit/e0fbeab95d2fd5ca657e433a22bbf82366d52586))
* use per-port QR code filename for multi-instance setups ([#839](https://github.com/vicwomg/pikaraoke/issues/839)) ([4a5cc98](https://github.com/vicwomg/pikaraoke/commit/4a5cc98677d44c4b3e3f3a6dc8fe0e6f13a29b75))
* windows installer hangs on winget list ([#815](https://github.com/vicwomg/pikaraoke/issues/815)) ([15f95d6](https://github.com/vicwomg/pikaraoke/commit/15f95d6dd52713df636245d73583b8cb2b7e86fe))

## [1.19.0](https://github.com/vicwomg/pikaraoke/compare/1.18.4...1.19.0) (2026-03-11)


### Features

* indonesian translation (via [@funkyfone](https://github.com/funkyfone)) ([#773](https://github.com/vicwomg/pikaraoke/issues/773)) ([0846e94](https://github.com/vicwomg/pikaraoke/commit/0846e94e97b21068aa93e29776888a1d6ae80861))
* live splash preference updates, fix custom score phrases ([#784](https://github.com/vicwomg/pikaraoke/issues/784)) ([393e82b](https://github.com/vicwomg/pikaraoke/commit/393e82b866eff2dc4adb3613f25a07ff174144e6))
* option to show clock on splash screen ([#767](https://github.com/vicwomg/pikaraoke/issues/767)) ([0985978](https://github.com/vicwomg/pikaraoke/commit/098597818fe2c9d43ff5a6acd021826911b579c7))
* YouTube preview streaming and improved search result cards ([#785](https://github.com/vicwomg/pikaraoke/issues/785)) ([e49d4b8](https://github.com/vicwomg/pikaraoke/commit/e49d4b811d0be6264486194423a48504859166b7))


### Bug Fixes

* batch song renamer and prepare for centralised song editing ([#783](https://github.com/vicwomg/pikaraoke/issues/783)) ([3d9989e](https://github.com/vicwomg/pikaraoke/commit/3d9989e3f3f2f1ee6afe8126b2ab86ab88f24f65))
* browser and edit page navigation improvements ([#772](https://github.com/vicwomg/pikaraoke/issues/772)) ([61d4ca6](https://github.com/vicwomg/pikaraoke/commit/61d4ca65fd2b8928e440cce70216f7c74a80dfb8))
* centralise edit and batch song renamer functions ([#791](https://github.com/vicwomg/pikaraoke/issues/791)) ([f1fecc5](https://github.com/vicwomg/pikaraoke/commit/f1fecc5b99b8a86cc47b3165857a19814dd41b69))
* exception when opening splash screen ([#788](https://github.com/vicwomg/pikaraoke/issues/788)) ([38f2582](https://github.com/vicwomg/pikaraoke/commit/38f2582eb52d61dff1258cd0d82b90652fd556d7))
* handle .ass subtitle files in delete and rename operations ([#769](https://github.com/vicwomg/pikaraoke/issues/769)) ([e476c40](https://github.com/vicwomg/pikaraoke/commit/e476c40f44ade0daaf807c62539c36e6220cc8eb))
* prevent direct download from downloading playlists ([#766](https://github.com/vicwomg/pikaraoke/issues/766)) ([38f38f8](https://github.com/vicwomg/pikaraoke/commit/38f38f88fb78a986d1c878ce9252834f05876d41))
* support multiple sections in the config file ([#776](https://github.com/vicwomg/pikaraoke/issues/776)) ([f08b766](https://github.com/vicwomg/pikaraoke/commit/f08b766733fcf5654ebe8dd4e180223132cc7b19))
* update yt-dlp to 2026.02.21 ([#789](https://github.com/vicwomg/pikaraoke/issues/789)) ([66e365e](https://github.com/vicwomg/pikaraoke/commit/66e365e9545c5b1c385fb6606e0a92760bdf146f))
* upgrade yt-dlp to 2026.03.03 ([#798](https://github.com/vicwomg/pikaraoke/issues/798)) ([ee7cf31](https://github.com/vicwomg/pikaraoke/commit/ee7cf3164b04666c7467f584a82996f36f5dd437))
* use os.path.join for download path instead of trailing slash hack ([#770](https://github.com/vicwomg/pikaraoke/issues/770)) ([ee1ce2f](https://github.com/vicwomg/pikaraoke/commit/ee1ce2f6c010d948f690991abe8f7d36e7bb8f9a))

## [1.18.4](https://github.com/vicwomg/pikaraoke/compare/1.18.3...1.18.4) (2026-02-09)


### Bug Fixes

* docker yt-dlp upgrade fails, bump yt-dlp version ([#764](https://github.com/vicwomg/pikaraoke/issues/764)) ([b2d3d9b](https://github.com/vicwomg/pikaraoke/commit/b2d3d9bf122e393a49e3578f903324d4aac13673))
* installation on windows to include C++ distributable ([#763](https://github.com/vicwomg/pikaraoke/issues/763)) ([a02f14f](https://github.com/vicwomg/pikaraoke/commit/a02f14fc45d8ee349544f78becd90c9f4a97db58))

## [1.18.3](https://github.com/vicwomg/pikaraoke/compare/1.18.2...1.18.3) (2026-02-03)


### Bug Fixes

* correctly allow or block editing of files ([#742](https://github.com/vicwomg/pikaraoke/issues/742)) ([385dffb](https://github.com/vicwomg/pikaraoke/commit/385dffb4f4222c3f086adf34d135ef527ce7b19c))
* Menu icon doesn't auto-hide on some browsers ([#744](https://github.com/vicwomg/pikaraoke/issues/744)) ([ada0d0c](https://github.com/vicwomg/pikaraoke/commit/ada0d0cd354f3fb61fee218083c1195d4f7dc6a4))
* **splash:** add CJK/Cyrillic/Thai subtitle support ([#750](https://github.com/vicwomg/pikaraoke/issues/750)) ([ba116f1](https://github.com/vicwomg/pikaraoke/commit/ba116f18cfac8227e8cff8b52043e7966141bff7)), closes [#748](https://github.com/vicwomg/pikaraoke/issues/748)
* **splash:** start screensaver idle timer on initialization ([#749](https://github.com/vicwomg/pikaraoke/issues/749)) ([c275bfa](https://github.com/vicwomg/pikaraoke/commit/c275bfad565c3b399a04aef7ee25fb7bc1c2841c))
* upgrade yt-dlp to 2026.1.31 ([#752](https://github.com/vicwomg/pikaraoke/issues/752)) ([9db210a](https://github.com/vicwomg/pikaraoke/commit/9db210a120f07c2d5cc8e209905c30bbe0de9b15))


### Performance Improvements

* improve docker build speed, image size, and add smoke test ([#741](https://github.com/vicwomg/pikaraoke/issues/741)) ([b5450b5](https://github.com/vicwomg/pikaraoke/commit/b5450b5f198cdab8be8f1131017528d959bb18b5))
* remove python handling from installer, uv takes care of it ([#740](https://github.com/vicwomg/pikaraoke/issues/740)) ([e605368](https://github.com/vicwomg/pikaraoke/commit/e605368e610ee1f364e0506447556c2c144227b1))


### Documentation

* **translation:** update translation files ([#754](https://github.com/vicwomg/pikaraoke/issues/754)) ([c42bcdc](https://github.com/vicwomg/pikaraoke/commit/c42bcdc633168afa87e52af6facb62cc5772ffe7))

## [1.18.2](https://github.com/vicwomg/pikaraoke/compare/1.18.1...1.18.2) (2026-01-30)


### Bug Fixes

* download status, edit song not working ([#736](https://github.com/vicwomg/pikaraoke/issues/736)) ([d8ef52c](https://github.com/vicwomg/pikaraoke/commit/d8ef52ca18ed5fbcefc4d9789a6a24ab8617079e))
* relative logo paths don't work ([#738](https://github.com/vicwomg/pikaraoke/issues/738)) ([80dbb04](https://github.com/vicwomg/pikaraoke/commit/80dbb0484096d3b32b52b3fedc6752db03b021d5))


### Documentation

* much-needed readme / github pages / logo refresh ([#733](https://github.com/vicwomg/pikaraoke/issues/733)) ([338742e](https://github.com/vicwomg/pikaraoke/commit/338742e186c1b892dcf7442e1cd544d2a05736fb))

## [1.18.1](https://github.com/vicwomg/pikaraoke/compare/1.18.0...1.18.1) (2026-01-30)


### Bug Fixes

* apply correct scaling to screen saver and subtitles ([#724](https://github.com/vicwomg/pikaraoke/issues/724)) ([2bf2048](https://github.com/vicwomg/pikaraoke/commit/2bf204866f5145a95287662fc79f385b66995ec4))
* bg music setting also disables bg video, add bg music disable setting to UI ([#731](https://github.com/vicwomg/pikaraoke/issues/731)) ([6e6a2bb](https://github.com/vicwomg/pikaraoke/commit/6e6a2bb7e1bf665d50e933a716b6e6d7f2c7e41f))
* OSX installer installs ffmpeg that cannot transpose ([#723](https://github.com/vicwomg/pikaraoke/issues/723)) ([9ae4b9f](https://github.com/vicwomg/pikaraoke/commit/9ae4b9f18aa9baaef5b0418c2d31ff81e0e57e22))
* some browsers flash an ugly grey screen before video starts ([#730](https://github.com/vicwomg/pikaraoke/issues/730)) ([fd2fc4e](https://github.com/vicwomg/pikaraoke/commit/fd2fc4eb59133595bb02d4ee91901b3de66c9a3f))
* yt-dlp update to 2026.1.29 ([#729](https://github.com/vicwomg/pikaraoke/issues/729)) ([64895b3](https://github.com/vicwomg/pikaraoke/commit/64895b3b9c241d2ca4f6e5420c1a995c9282b994))


### Performance Improvements

* use uv tool for installs, improve smoke tests ([#726](https://github.com/vicwomg/pikaraoke/issues/726)) ([c790e9f](https://github.com/vicwomg/pikaraoke/commit/c790e9f61c807119acf0e516585aa6b6e8793736))

## [1.18.0](https://github.com/vicwomg/pikaraoke/compare/1.17.2...1.18.0) (2026-01-28)


### Features

* add tests for queue socketio and regression ([#711](https://github.com/vicwomg/pikaraoke/issues/711)) ([40449f4](https://github.com/vicwomg/pikaraoke/commit/40449f4301326fc2478ed41879c25804d2e7041c))
* centralise background media handling ([#710](https://github.com/vicwomg/pikaraoke/issues/710)) ([a18c4d7](https://github.com/vicwomg/pikaraoke/commit/a18c4d7606ff185dcfaee04dac26303d5557fd5a))
* multiple splash screen synchronization and master/slave modes ([#708](https://github.com/vicwomg/pikaraoke/issues/708)) ([e71e044](https://github.com/vicwomg/pikaraoke/commit/e71e044b21a152bce26877668bdd629f93475234))
* one-liner pikaraoke install scripts [#713](https://github.com/vicwomg/pikaraoke/issues/713) ([#714](https://github.com/vicwomg/pikaraoke/issues/714)) ([25d51e3](https://github.com/vicwomg/pikaraoke/commit/25d51e314987b12c3be25ab80d2b6839b706849f))
* splash screen url scaling ([#715](https://github.com/vicwomg/pikaraoke/issues/715)) ([a04e6a2](https://github.com/vicwomg/pikaraoke/commit/a04e6a2998f8c62ac9c9905dd771277d299b1c0b))
* update docker files to reflect app data directory ([#709](https://github.com/vicwomg/pikaraoke/issues/709)) ([9ec6d72](https://github.com/vicwomg/pikaraoke/commit/9ec6d72687e8905ee94b786eeecdbb68574a402b))
* yt-dlp simplify install and launch versions, enable async updates  ([#718](https://github.com/vicwomg/pikaraoke/issues/718)) ([96f23e8](https://github.com/vicwomg/pikaraoke/commit/96f23e89d433c9cdf4cbf433917ada9554a2d3eb))


### Bug Fixes

* incorrect install script URLs ([#716](https://github.com/vicwomg/pikaraoke/issues/716)) ([109a918](https://github.com/vicwomg/pikaraoke/commit/109a918cb8f363d2a36c837cfbcd21dbe2992ab7))

## [1.17.2](https://github.com/vicwomg/pikaraoke/compare/1.17.1...1.17.2) (2026-01-22)


### Bug Fixes

* download + queue broken on windows for songs with special chars ([#702](https://github.com/vicwomg/pikaraoke/issues/702)) ([f399b57](https://github.com/vicwomg/pikaraoke/commit/f399b5773476eb19acddfb3197f30cb386227445))
* splash up next does not update on new queue reorder actions ([#701](https://github.com/vicwomg/pikaraoke/issues/701)) ([7b3909a](https://github.com/vicwomg/pikaraoke/commit/7b3909a8a2270b43b7773dec878de05f4f227c0e))

## [1.17.1](https://github.com/vicwomg/pikaraoke/compare/1.17.0...1.17.1) (2026-01-20)


### Bug Fixes

* bad merge deleted download status feature ([#690](https://github.com/vicwomg/pikaraoke/issues/690)) ([b57962d](https://github.com/vicwomg/pikaraoke/commit/b57962de30e37042e1f38be9cf3fc1af6c357f85))
* improve logging: yt-dlp upgrades and pikaraoke version ([#693](https://github.com/vicwomg/pikaraoke/issues/693)) ([3854a4f](https://github.com/vicwomg/pikaraoke/commit/3854a4f57578c8f0477691d35baebde94c5f8290))

## [1.17.0](https://github.com/vicwomg/pikaraoke/compare/1.16.0...1.17.0) (2026-01-19)


### Features

* drag+drop queue reordering, move to top/bottom ([#676](https://github.com/vicwomg/pikaraoke/issues/676)) ([944447a](https://github.com/vicwomg/pikaraoke/commit/944447abecb02c7b2e3d65ef011ce0e06ed77254))
* fix logging import for file_resolver ([#675](https://github.com/vicwomg/pikaraoke/issues/675)) ([039fedb](https://github.com/vicwomg/pikaraoke/commit/039fedb326e4a70fe33bdfb7fea762c6bce9d3e4))
* Refactor file storage to use platform-specific data directories ([#643](https://github.com/vicwomg/pikaraoke/issues/643)) ([bcd4c52](https://github.com/vicwomg/pikaraoke/commit/bcd4c526710573421896b48b8aea9d79cb28fd55))
* Replace Selenium with direct browser subprocess launching ([#670](https://github.com/vicwomg/pikaraoke/issues/670)) ([ac70a27](https://github.com/vicwomg/pikaraoke/commit/ac70a271f4fa519f801bb08c6e5918796224b999))
* show download queue with realtime progress bar ([#661](https://github.com/vicwomg/pikaraoke/issues/661)) ([233eb4a](https://github.com/vicwomg/pikaraoke/commit/233eb4a3b3ea17201e8bd8c3ff8849f2f5265e80))
* Smart Queue (Round-Robin Fair Play) ([#677](https://github.com/vicwomg/pikaraoke/issues/677)) ([239b530](https://github.com/vicwomg/pikaraoke/commit/239b53042bebdea77d8d8ad1cbf68b4785e30ff3))
* Update dependencies ([#679](https://github.com/vicwomg/pikaraoke/issues/679)) ([7c102d0](https://github.com/vicwomg/pikaraoke/commit/7c102d0b6beb179b1dd6700319c140b00cd01c85))


### Bug Fixes

* api-docs job failing ([#647](https://github.com/vicwomg/pikaraoke/issues/647)) ([163e59f](https://github.com/vicwomg/pikaraoke/commit/163e59f68ad5ec7b5f12fc2134c8dcee44f619b3))
* autoplay detection test positive, mobile layout issue ([#688](https://github.com/vicwomg/pikaraoke/issues/688)) ([4836cbe](https://github.com/vicwomg/pikaraoke/commit/4836cbe7c689088be6229657bd9b9f6eb8f659b1))
* delete file not working since upgrade to SPA architecture ([#673](https://github.com/vicwomg/pikaraoke/issues/673)) ([ecdc730](https://github.com/vicwomg/pikaraoke/commit/ecdc73034bcb14e1afee8660166bb4f3da995594))
* Docker entrypoint args not separated properly ([#678](https://github.com/vicwomg/pikaraoke/issues/678)) ([ba9d12b](https://github.com/vicwomg/pikaraoke/commit/ba9d12b170011513066d141b79619bde9ccdaada))
* flasgger incompatibilities, disable by default ([#646](https://github.com/vicwomg/pikaraoke/issues/646)) ([452b847](https://github.com/vicwomg/pikaraoke/commit/452b847a7129f4e0372d1daa4d83dea8151bc500))
* gitignore for Claude local directory ([#663](https://github.com/vicwomg/pikaraoke/issues/663)) ([0b16065](https://github.com/vicwomg/pikaraoke/commit/0b16065bef07d924eec6848248960da78d99b426))
* Growing request URL when browsing pages of songs ([#644](https://github.com/vicwomg/pikaraoke/issues/644)) ([0025fb8](https://github.com/vicwomg/pikaraoke/commit/0025fb888d4fc266e694ce513a8c2435fe1e921f))
* hide chrome warnings unless log level debug ([#649](https://github.com/vicwomg/pikaraoke/issues/649)) ([62fb1e6](https://github.com/vicwomg/pikaraoke/commit/62fb1e6ad7a3f8c2364f43f0a114fdfc29c52baa))
* make sure title renders correctly on splash page ([#671](https://github.com/vicwomg/pikaraoke/issues/671)) ([69aa7d2](https://github.com/vicwomg/pikaraoke/commit/69aa7d2206b8d1951b2ca5183f0a8c45ce45a5ed))
* prevent autoplay race condition and improve autoplay detection ([#682](https://github.com/vicwomg/pikaraoke/issues/682)) ([06ea6f1](https://github.com/vicwomg/pikaraoke/commit/06ea6f1875cb4eef41b49d23c92afa2b3522f30a))
* race conditions on slow hardware causing playback failure ([#680](https://github.com/vicwomg/pikaraoke/issues/680)) ([9abc0dd](https://github.com/vicwomg/pikaraoke/commit/9abc0ddcd7ae728a0a400ba4099484e0847fad7c))
* slow info.html page load due to CPU check ([#659](https://github.com/vicwomg/pikaraoke/issues/659)) ([f98172f](https://github.com/vicwomg/pikaraoke/commit/f98172fcefd3f1e38e7c36c4579bc38f49398cfd))
* Splash Page ?confirm=false not working  ([#658](https://github.com/vicwomg/pikaraoke/issues/658)) ([ef99671](https://github.com/vicwomg/pikaraoke/commit/ef9967113a678deb58619d2e96cf9565ce3d7e11))
* Use absolute paths for .ass, bg video and bg audio ([#652](https://github.com/vicwomg/pikaraoke/issues/652)) ([d65aab9](https://github.com/vicwomg/pikaraoke/commit/d65aab91313687e1750252cc9a5164fb42521788))
* use flasgger stable version for compatibility ([#668](https://github.com/vicwomg/pikaraoke/issues/668)) ([da9b9be](https://github.com/vicwomg/pikaraoke/commit/da9b9bed3d0d55fa842287de1465a8452d96fc54))


### Documentation

* Add Claude Code guidance ([#655](https://github.com/vicwomg/pikaraoke/issues/655)) ([9c566bc](https://github.com/vicwomg/pikaraoke/commit/9c566bc56f1d85b930a581eff78e826d3ed5f7bd))
* update readme to remove reference to chromedriver ([#683](https://github.com/vicwomg/pikaraoke/issues/683)) ([bfab3dd](https://github.com/vicwomg/pikaraoke/commit/bfab3dd3914cd5468c04c3d2c78166ecca18ecbb))

## [1.16.0](https://github.com/vicwomg/pikaraoke/compare/1.15.3...1.16.0) (2026-01-05)


### Features

* collapsable submenus in settings area, style tweaks ([#634](https://github.com/vicwomg/pikaraoke/issues/634)) ([9ecb6af](https://github.com/vicwomg/pikaraoke/commit/9ecb6af1771471667edb3ffb8710ab072208f48f))
* launch on external display with: --external-monitor ([#624](https://github.com/vicwomg/pikaraoke/issues/624)) ([c2ff91d](https://github.com/vicwomg/pikaraoke/commit/c2ff91d7ca1254fc8672871b4757ecbf458fe21f))
* optimize web UIs with SPA architecture, add --browse-results-per-page CLI parameter ([#619](https://github.com/vicwomg/pikaraoke/issues/619)) ([c12bee0](https://github.com/vicwomg/pikaraoke/commit/c12bee0d2764458853ff656b5ee35a75c05207d1))
* support Aegisub subtitle format (thanks [@italozaina](https://github.com/italozaina)) ([#635](https://github.com/vicwomg/pikaraoke/issues/635)) ([1254091](https://github.com/vicwomg/pikaraoke/commit/1254091ba6e45b3c5c95953703e625d29504d593))


### Bug Fixes

* shutdown/restart buttons don't show in settings screen for raspberry pi ([#633](https://github.com/vicwomg/pikaraoke/issues/633)) ([2854369](https://github.com/vicwomg/pikaraoke/commit/2854369320256b11989f022e640dbe6ee9623fac))

## [1.15.3](https://github.com/vicwomg/pikaraoke/compare/1.15.2...1.15.3) (2026-01-04)


### Bug Fixes

* restore broken release workflow, optimize smoke test ([#629](https://github.com/vicwomg/pikaraoke/issues/629)) ([0ffc6b4](https://github.com/vicwomg/pikaraoke/commit/0ffc6b42bd1a5d933b63e8afb4f6ea8db4b0685e))

## [1.15.2](https://github.com/vicwomg/pikaraoke/compare/1.15.1...1.15.2) (2026-01-04)


### Bug Fixes

* hq video downloads stopped working [#625](https://github.com/vicwomg/pikaraoke/issues/625) ([#626](https://github.com/vicwomg/pikaraoke/issues/626)) ([9cd49d2](https://github.com/vicwomg/pikaraoke/commit/9cd49d21e0e1f98d8c6633783f03b1412fed96ef))

## [1.15.1](https://github.com/vicwomg/pikaraoke/compare/1.15.0...1.15.1) (2026-01-04)


### Bug Fixes

* repair broken translations ([#620](https://github.com/vicwomg/pikaraoke/issues/620)) ([d9e2eb3](https://github.com/vicwomg/pikaraoke/commit/d9e2eb3cc1e69b6ad8e49ce7b96daafc54b3b390))
* settings persistence / broken typecasting ([#621](https://github.com/vicwomg/pikaraoke/issues/621)) ([29fa3aa](https://github.com/vicwomg/pikaraoke/commit/29fa3aa43f10c0868a97e8ccc8145d87361168d7))

## [1.15.0](https://github.com/vicwomg/pikaraoke/compare/1.14.3...1.15.0) (2026-01-03)


### Features

* enable setting preferred language via CLI [#549](https://github.com/vicwomg/pikaraoke/issues/549) ([#593](https://github.com/vicwomg/pikaraoke/issues/593)) ([e6afe96](https://github.com/vicwomg/pikaraoke/commit/e6afe961283baf9f1196fc45103815d712054ed5))
* implement HLS streaming option, optimize for pi3 ([#598](https://github.com/vicwomg/pikaraoke/issues/598)) ([f1e54b3](https://github.com/vicwomg/pikaraoke/commit/f1e54b388c0c016b7f7ed591063b856b56b9c1d2))
* serialize/queue downloads from yt-dlp ([#601](https://github.com/vicwomg/pikaraoke/issues/601)) ([5a2d46b](https://github.com/vicwomg/pikaraoke/commit/5a2d46bdfb0fb4e124ca884a224a7573b6e1b074))


### Bug Fixes

* config boolean preferences set to False are ignored ([#609](https://github.com/vicwomg/pikaraoke/issues/609)) ([2930401](https://github.com/vicwomg/pikaraoke/commit/29304011bf83afc3da2c96256ac5ddb45f1cee0b))
* improve ip detection x-platform with psutil ([#616](https://github.com/vicwomg/pikaraoke/issues/616)) ([0de3455](https://github.com/vicwomg/pikaraoke/commit/0de34558f0b9307dc035fdf523301941e6cf3597))
* improve windows ip/chromedriver detection ([#610](https://github.com/vicwomg/pikaraoke/issues/610)) ([4dd9509](https://github.com/vicwomg/pikaraoke/commit/4dd9509009634d8a08349ec60d83bd31a5f42aa4))
* splash screen menu loads page twice ([#614](https://github.com/vicwomg/pikaraoke/issues/614)) ([b19abd8](https://github.com/vicwomg/pikaraoke/commit/b19abd86cbec89e7fc90c725899900169e39af75))
* use hls.js on mobile safari for better stability ([#604](https://github.com/vicwomg/pikaraoke/issues/604)) ([bd8bb9c](https://github.com/vicwomg/pikaraoke/commit/bd8bb9c48b9cf98289d0b8449d360b9ba53dd096))


### Performance Improvements

* hls_playlist_type=event for progressive HLS streaming ([#608](https://github.com/vicwomg/pikaraoke/issues/608)) ([5a3239a](https://github.com/vicwomg/pikaraoke/commit/5a3239a4717904ad7365460a3bdd911885020578))
* optimize song list editing ([#613](https://github.com/vicwomg/pikaraoke/issues/613)) ([4727550](https://github.com/vicwomg/pikaraoke/commit/4727550365a687e7b3986d27ec47a5a25c985e35))


### Documentation

* update readme with current chromium install cmds ([ed418d6](https://github.com/vicwomg/pikaraoke/commit/ed418d6a3e434a5d9fe961a091c3bdac7e0946be))

## [1.14.3](https://github.com/vicwomg/pikaraoke/compare/1.14.2...1.14.3) (2025-12-24)


### Bug Fixes

* superficial commit to fix build ([225e2fc](https://github.com/vicwomg/pikaraoke/commit/225e2fc824d1456c86427b97107c383052a0d309))

## [1.14.2](https://github.com/vicwomg/pikaraoke/compare/1.14.1...1.14.2) (2025-12-23)

### Features

- Styling refresh to latest bulma https://github.com/vicwomg/pikaraoke/commit/405dc4fef17d2d88ac41fd6ec940383c8f422139
- Updated settings page https://github.com/vicwomg/pikaraoke/commit/405dc4fef17d2d88ac41fd6ec940383c8f422139
- Edit performance rating from settings page https://github.com/vicwomg/pikaraoke/commit/405dc4fef17d2d88ac41fd6ec940383c8f422139
- Bulk song name editor https://github.com/vicwomg/pikaraoke/commit/405dc4fef17d2d88ac41fd6ec940383c8f422139
- Added a default value for the YouTube field to improve user experience. https://github.com/vicwomg/pikaraoke/commit/405dc4fef17d2d88ac41fd6ec940383c8f422139
- Clicking on the video thumbnail now opens a modal allowing users to preview the video. https://github.com/vicwomg/pikaraoke/commit/405dc4fef17d2d88ac41fd6ec940383c8f422139

### Bug Fixes

- update api docs job failing ([3bad488](https://github.com/vicwomg/pikaraoke/commit/3bad488e3b929b1afd30d43f6c87ffffafd75ca8))
- Fix mic icon not showing on splash screen https://github.com/vicwomg/pikaraoke/commit/405dc4fef17d2d88ac41fd6ec940383c8f422139
- Clear button — when the user selected a song and clicked the clear button, the input field was not being cleared. https://github.com/vicwomg/pikaraoke/commit/405dc4fef17d2d88ac41fd6ec940383c8f422139
- "Search/Add to queue" button — when the user typed something and then deleted all text, the button was incorrectly switching to "Add to queue". https://github.com/vicwomg/pikaraoke/commit/405dc4fef17d2d88ac41fd6ec940383c8f422139

### Documentation

- api docs and python project modernization ([d709de32](https://github.com/vicwomg/pikaraoke/commit/d709de328b37d044fb463137847a45ea902476e1))

## [1.14.1](https://github.com/vicwomg/pikaraoke/compare/1.14.0...1.14.1) (2025-11-27)

### Bug Fixes

- Update yt-dlp to 2025.11.12, add js runtime support ([#541](https://github.com/vicwomg/pikaraoke/issues/541)) ([#553](https://github.com/vicwomg/pikaraoke/issues/553)) ([127c22b](https://github.com/vicwomg/pikaraoke/commit/127c22be12e6db1fc03e338773d07bd2be995585))

### Documentation

- recommend [@lvmasterrj](https://github.com/lvmasterrj) windows install script ([d5bcab7](https://github.com/vicwomg/pikaraoke/commit/d5bcab79e4d754b1d65fcafa0b9cd77418c29f2b))

## [1.14.0](https://github.com/vicwomg/pikaraoke/compare/1.13.0...1.14.0) (2025-11-11)

### Features

- allow specifying yt-dlp args in CLI [#537](https://github.com/vicwomg/pikaraoke/issues/537) ([09cf7e8](https://github.com/vicwomg/pikaraoke/commit/09cf7e85e29518c06148aba9ceafbc50f449db29))
- persist "non-karaoke" checkbox state [#536](https://github.com/vicwomg/pikaraoke/issues/536) ([b1a2732](https://github.com/vicwomg/pikaraoke/commit/b1a2732fa1b9c0d32a5937d1c9c6158a2a0780a5))
- prefer h264 codec for youtube download ([#535](https://github.com/vicwomg/pikaraoke/issues/535)) ([38f3dc9](https://github.com/vicwomg/pikaraoke/commit/38f3dc96eed6714cae4f935cbed3d3d5379b74b8))
- russian translation from [@avlubimov](https://github.com/avlubimov) ([6ed5e27](https://github.com/vicwomg/pikaraoke/commit/6ed5e2700b9d5231c812f7b8fe2f24b6fdb29d67))

### Bug Fixes

- unidecode breaks search, add pycharm to gitignore ([#540](https://github.com/vicwomg/pikaraoke/issues/540)) ([467c65d](https://github.com/vicwomg/pikaraoke/commit/467c65d67910ecd2828a64b0c3592a6a2c1c2ddf))

## [1.13.0](https://github.com/vicwomg/pikaraoke/compare/1.12.0...1.13.0) (2025-08-02)

### Features

- Upscale CDG using nearest neigbor algorithm [#511](https://github.com/vicwomg/pikaraoke/issues/511) ([4326f66](https://github.com/vicwomg/pikaraoke/commit/4326f6676cdd8c67933058224cb594247c77fe41))

### Bug Fixes

- error launching on pi: iwconfig is not found [#510](https://github.com/vicwomg/pikaraoke/issues/510) ([b329664](https://github.com/vicwomg/pikaraoke/commit/b3296645dea96d9b668527c976ac293b3789ff6f))
- proxy error "not an accepted origin" [#519](https://github.com/vicwomg/pikaraoke/issues/519) ([#523](https://github.com/vicwomg/pikaraoke/issues/523)) ([c7a90cf](https://github.com/vicwomg/pikaraoke/commit/c7a90cf6e49613284217f969f54122bea65abff9))
- settings checkbox show incorrect state when False ([18e5751](https://github.com/vicwomg/pikaraoke/commit/18e5751eebc564f7d5b919a373b3b4e22873c1dd))
- update outdated translation files ([4dc5432](https://github.com/vicwomg/pikaraoke/commit/4dc5432144892e1efd02e8b38c8fbc6afecc17c2))

### Documentation

- update translation files ([3836d17](https://github.com/vicwomg/pikaraoke/commit/3836d17e1878e56ad06dadd63ed9c0d418c4e0f3))

## [1.12.0](https://github.com/vicwomg/pikaraoke/compare/1.11.1...1.12.0) (2025-07-31)

### Features

- update VE spanish translation 2025 ([#518](https://github.com/vicwomg/pikaraoke/issues/518)) ([50c2411](https://github.com/vicwomg/pikaraoke/commit/50c24115555fd8ab65ac9189542a4ff57333ffd5))
- ZH_TW i18n support and language change UI ([#517](https://github.com/vicwomg/pikaraoke/issues/517)) ([271b426](https://github.com/vicwomg/pikaraoke/commit/271b426a60b89150602827da72d0c50d88bfacfb))

### Bug Fixes

- code quality issues ([af29ecf](https://github.com/vicwomg/pikaraoke/commit/af29ecf630940521bb9b6e9c0bc2e2facfbae816))
- relax yml lint requirements ([22b5335](https://github.com/vicwomg/pikaraoke/commit/22b53351da892ef46f0b7f90df17470e39cfd61b))

## [1.11.1](https://github.com/vicwomg/pikaraoke/compare/1.11.0...1.11.1) (2025-04-26)

### Bug Fixes

- fix merge conflict ([d35ee93](https://github.com/vicwomg/pikaraoke/commit/d35ee93ed286392e92c82984def99ad97d703d81))

### Documentation

- Add correct dockerhub URL ([757b65b](https://github.com/vicwomg/pikaraoke/commit/757b65b1c8ec259844e7d3dfe445099eb27dbd0b))
- add french translation ([#505](https://github.com/vicwomg/pikaraoke/issues/505)) ([d55fbdf](https://github.com/vicwomg/pikaraoke/commit/d55fbdf46c13f58120b4a774c5cab2a8f4306b7b))
- add Italian translation ([26dc459](https://github.com/vicwomg/pikaraoke/commit/26dc459bff15fce3020a5f6e9fbb8f51c2bc4fea))
- fix translation errors ([aa8aff7](https://github.com/vicwomg/pikaraoke/commit/aa8aff77320dbafd99defcbc871880209f2cfbb7))

## [1.11.0](https://github.com/vicwomg/pikaraoke/compare/1.10.3...1.11.0) (2025-02-08)

### Features

- add support for adjusting a/v sync ([#489](https://github.com/vicwomg/pikaraoke/issues/489)) ([489d2ef](https://github.com/vicwomg/pikaraoke/commit/489d2ef214b2951bb2373cedca1ee5db3b0277ba))

### Bug Fixes

- high quality video flag state not displaying in info.html ([3bc7719](https://github.com/vicwomg/pikaraoke/commit/3bc7719397902070073256aa9efff7dd989eb1ca))
- installed eventlet python package prevents launch ([99496cd](https://github.com/vicwomg/pikaraoke/commit/99496cdc643530fc45c7e75b5855e31a3d8b80e3))

### Documentation

- PT-BR translation for Pikaraoke ([455c528](https://github.com/vicwomg/pikaraoke/commit/455c528526ebe786d974d62c8249b428d34159b0))

## [1.10.3](https://github.com/vicwomg/pikaraoke/compare/1.10.2...1.10.3) (2025-01-21)

### Bug Fixes

- confirmation override breaks video playback ([a372d52](https://github.com/vicwomg/pikaraoke/commit/a372d520a5b70c079d2c012952e61ed1f5c9da45))

## [1.10.2](https://github.com/vicwomg/pikaraoke/compare/1.10.1...1.10.2) (2025-01-21)

### Bug Fixes

- Add German translation ([70a9557](https://github.com/vicwomg/pikaraoke/commit/70a95576d6e8e881e1a5afd226142a169044304d))

## [1.10.1](https://github.com/vicwomg/pikaraoke/compare/1.10.0...1.10.1) (2025-01-14)

### Bug Fixes

- Docker build not working in CI ([cd3d9ae](https://github.com/vicwomg/pikaraoke/commit/cd3d9ae3ad7b0fa9426744e118a73055869b2670))

### Documentation

- add additional language templates: NO, RU, TH ([a3c447f](https://github.com/vicwomg/pikaraoke/commit/a3c447fec588cf3c1b57eb06e87bf4d5755fae29))
- update readme for clarity and brevity ([2bfa77f](https://github.com/vicwomg/pikaraoke/commit/2bfa77fc0ea8ca4f1d8dbb5a3c8310bc732cd47a))

## [1.10.0](https://github.com/vicwomg/pikaraoke/compare/1.9.0...1.10.0) (2025-01-14)

### Features

- add placeholder translation files for common languages ([30c9d5b](https://github.com/vicwomg/pikaraoke/commit/30c9d5ba791a577ea7333bec48625f71b2245c7c))
- support for specifying yt-dlp proxy ([e276fbf](https://github.com/vicwomg/pikaraoke/commit/e276fbfe1ae3b7495fe7750bdcb15bd948c7eb72))

### Performance Improvements

- use websocket for player communication ([#466](https://github.com/vicwomg/pikaraoke/issues/466)) ([bbd0360](https://github.com/vicwomg/pikaraoke/commit/bbd036073ef456cdb4e213161cdccea51065b7c5))

## [1.9.0](https://github.com/vicwomg/pikaraoke/compare/1.8.0...1.9.0) (2025-01-08)

### Features

- support splash screen background video ([#464](https://github.com/vicwomg/pikaraoke/issues/464)) ([5774208](https://github.com/vicwomg/pikaraoke/commit/5774208b95ff8530f564ae62c52af69eba4e65bf))

### Bug Fixes

- allow mp4 files in create_random_playlist, add max_songs param ([5c2db91](https://github.com/vicwomg/pikaraoke/commit/5c2db915dc2a72dde93fd2c9f922b598a2a7e027))
- missing delayed halt function ([9cf7ab8](https://github.com/vicwomg/pikaraoke/commit/9cf7ab87e9a67d5a042cc2f97f48e9b789f39ba5))
- tmp directory is not writeable in android [#549](https://github.com/vicwomg/pikaraoke/issues/549) ([b06367b](https://github.com/vicwomg/pikaraoke/commit/b06367b69d7a0dace7c9555f46353028bacb4cd1))
- volume_change logging error, remove logging in bg_playlist ([147364c](https://github.com/vicwomg/pikaraoke/commit/147364cb59c48623e25f02f83e24fe1401692f53))

## [1.8.0](https://github.com/vicwomg/pikaraoke/compare/1.7.0...1.8.0) (2025-01-03)

### Features

- add more user preferences to info screen ([39fb27b](https://github.com/vicwomg/pikaraoke/commit/39fb27ba844c860ada8dd2b92cb5e0a852f39860))
- add parameter for full buffering approach ([dd9dba6](https://github.com/vicwomg/pikaraoke/commit/dd9dba61ed8d83c3d40c7c0dda24cc11bba832d5))
- add timestamp to splash screen ([#452](https://github.com/vicwomg/pikaraoke/issues/452)) ([405b1f3](https://github.com/vicwomg/pikaraoke/commit/405b1f3984739f7036653659bf15be388727884a))
- allow CLI arg to specify transcode buffer size ([0a6d0bd](https://github.com/vicwomg/pikaraoke/commit/0a6d0bd2ea7fb26c5887737163bcb8678161a12c))
- allow randomized background music from user-specified dir ([a9307f1](https://github.com/vicwomg/pikaraoke/commit/a9307f1d74132905b2ad2d71e26572daf6b254e0))
- background music, score screen, limit queue, stored prefs ([a70d959](https://github.com/vicwomg/pikaraoke/commit/a70d9595f3059c8de4e993070ddf8648ce2fe79f))
- fade volume transition on skip/play/pause [#180](https://github.com/vicwomg/pikaraoke/issues/180) ([2eeb211](https://github.com/vicwomg/pikaraoke/commit/2eeb2110bdda1affce8297e884e15f1cf9bb4555))
- run pikaraoke on a single port ([a523a52](https://github.com/vicwomg/pikaraoke/commit/a523a52ee4e3deb17c14e8f3ffb922d8dcf85c0f))
- support realtime(ish) notifications on splash screen ([823d83d](https://github.com/vicwomg/pikaraoke/commit/823d83d4f408229d7d43cd110e7d9433267959b4))

### Bug Fixes

- alpha bar not showing on files screen ([25cd3d3](https://github.com/vicwomg/pikaraoke/commit/25cd3d3307cf87603a99b42f394eb09a96019c94))
- audit / clean up translations ([1ca27fc](https://github.com/vicwomg/pikaraoke/commit/1ca27fc59e68662c23b06d81f10810766c05e779))
- change buffer_size to be measured in kb ([3ea97cb](https://github.com/vicwomg/pikaraoke/commit/3ea97cbc172d37b4023b27d1e3f8621dca8fb160))
- chunked stream failures on raspberry pi ([#454](https://github.com/vicwomg/pikaraoke/issues/454)) ([8516b4f](https://github.com/vicwomg/pikaraoke/commit/8516b4fb1e3974e9c63f3ac3e88d60ba7bfb452f))
- improve browser warning message ([7469037](https://github.com/vicwomg/pikaraoke/commit/746903745a919f28c501e86fe065f715c3f97d54))
- improve playback loop by using process exit codes ([45bad39](https://github.com/vicwomg/pikaraoke/commit/45bad39711a616eda0c64de193af4ce6d79d8aa5))
- media file path incorrect on windows ([4a38710](https://github.com/vicwomg/pikaraoke/commit/4a38710ac8a2063637c0e840a2a854437448839b))
- song restarts if now_playing status changes during score ([f4140a5](https://github.com/vicwomg/pikaraoke/commit/f4140a51be7eb4e72c4928f6ea347340a70e3094))
- splash menu iframe doesn't load over https ([677576b](https://github.com/vicwomg/pikaraoke/commit/677576b669777bbc74c0d9631a5ff265b8bf8acf))
- support concurrent splash screens [#448](https://github.com/vicwomg/pikaraoke/issues/448) ([#451](https://github.com/vicwomg/pikaraoke/issues/451)) ([5a5d9ea](https://github.com/vicwomg/pikaraoke/commit/5a5d9eac994e660feeda98e38f767c6af631aa78))
- track wont restart while paused ([f716af0](https://github.com/vicwomg/pikaraoke/commit/f716af04806df377b56276f579cf882a17b1c598))

### Performance Improvements

- only transcode files when necessary ([936c3cd](https://github.com/vicwomg/pikaraoke/commit/936c3cd915b7bef76fe33e96cb68aa90a82a1d7d))
- optimize docker build and arg handling ([185f937](https://github.com/vicwomg/pikaraoke/commit/185f9375e2d85daf1e28ea250acffc4c53b62251))

### Documentation

- simplify README, deprecate unused files ([c13ae28](https://github.com/vicwomg/pikaraoke/commit/c13ae28f97d1fafd30c0585bb6bae14836cea6b2))

## [1.7.0](https://github.com/vicwomg/pikaraoke/compare/1.6.1...1.7.0) (2024-12-24)

### Features

- add arm64/amd64 docker builds to release-please ci ([a07265f](https://github.com/vicwomg/pikaraoke/commit/a07265fbece73b49cef95d99dbf54d4a4dd457e3))
- add dockerization support ([f93168f](https://github.com/vicwomg/pikaraoke/commit/f93168fa5413c6cdc20c265934dc05a42c728be2))

### Bug Fixes

- commitlint error ([69cb031](https://github.com/vicwomg/pikaraoke/commit/69cb03170b325a111d4384c150b725f427d23968))
- File was being deleted even if it was in queue ([86dae29](https://github.com/vicwomg/pikaraoke/commit/86dae29b8fb279e5b8a410d22127cf20564359dd))
- Notification not being shown using Flask Flash ([497196a](https://github.com/vicwomg/pikaraoke/commit/497196a78285831492dd7f166f33513d19c29117))
- Transposing hangs when ffmpeg does not have librubberband ([#435](https://github.com/vicwomg/pikaraoke/issues/435)) ([8939e60](https://github.com/vicwomg/pikaraoke/commit/8939e6030aa967a18baf391c8499757708b0a73e))

## [1.6.1](https://github.com/vicwomg/pikaraoke/compare/1.6.0...1.6.1) (2024-12-02)

### Bug Fixes

- prevent hangs when volume change from exceeds max ([#429](https://github.com/vicwomg/pikaraoke/issues/429)) ([d097311](https://github.com/vicwomg/pikaraoke/commit/d0973114be53759f88a59d33112efffc72ebc6db))

## [1.6.0](https://github.com/vicwomg/pikaraoke/compare/1.5.2...1.6.0) (2024-11-23)

### Features

- Added support to Android via Termux App ([#423](https://github.com/vicwomg/pikaraoke/issues/423)) ([0118733](https://github.com/vicwomg/pikaraoke/commit/0118733d698263bc684829aeed69b3c589df43e5))

## [1.5.2](https://github.com/vicwomg/pikaraoke/compare/1.5.1...1.5.2) (2024-11-05)

### Bug Fixes

- admin passwords not working [#401](https://github.com/vicwomg/pikaraoke/issues/401) ([35550dc](https://github.com/vicwomg/pikaraoke/commit/35550dc858864aa928d5f25f75b57472826a11c0))
- broken upgrade path for --break-system-packages users ([9f01f23](https://github.com/vicwomg/pikaraoke/commit/9f01f23ebaabee2aa72b674ebe668d3247be571d))
- broken upgrade path for --break-system-packages users ([#395](https://github.com/vicwomg/pikaraoke/issues/395)) ([74c9dca](https://github.com/vicwomg/pikaraoke/commit/74c9dcaaf2d3a43bf93d4b179c2809be906855b5))
- Italian translation ([#415](https://github.com/vicwomg/pikaraoke/issues/415)) ([2c791c7](https://github.com/vicwomg/pikaraoke/commit/2c791c7f48129f84c9cf45dc2d857ad6742e4c0e))
- support orangepi devices as raspberry pi w/o hw accel ([658d381](https://github.com/vicwomg/pikaraoke/commit/658d381a82b0c87a321ab4f44d6eefea4bfb3bc0))

## [1.5.1](https://github.com/vicwomg/pikaraoke/compare/1.5.0...1.5.1) (2024-09-23)

### Bug Fixes

- 500 error when renaming while queued ([#399](https://github.com/vicwomg/pikaraoke/issues/399)) ([d84fcb3](https://github.com/vicwomg/pikaraoke/commit/d84fcb3ac8974a56e533c2bc3a2c2a58f91baee2))

## [1.5.0](https://github.com/vicwomg/pikaraoke/compare/1.4.1...1.5.0) (2024-09-04)

### Features

- add messages.mo file for es_VE translation ([3cd7d26](https://github.com/vicwomg/pikaraoke/commit/3cd7d2627f1e3ea2d44b482f896f9a6af750b1af))

### Bug Fixes

- song number overflows to add button when &gt; 999 songs [#379](https://github.com/vicwomg/pikaraoke/issues/379) ([a53c9e0](https://github.com/vicwomg/pikaraoke/commit/a53c9e00e144f5203bbecabe1a02f79dff739b68))

### Documentation

- move TROUBLESHOOTING to wiki ([331e814](https://github.com/vicwomg/pikaraoke/commit/331e814a5299189f5248c8595452af5985da3ef4))
- **readme:** recommend Bookworm OS over bullseye ([15598f2](https://github.com/vicwomg/pikaraoke/commit/15598f22e822e3c2014c63a866ecd3b72530698a))

## [1.4.1](https://github.com/vicwomg/pikaraoke/compare/1.4.0...1.4.1) (2024-09-03)

### Bug Fixes

- **ci:** missing long_description in build ([e5482b0](https://github.com/vicwomg/pikaraoke/commit/e5482b036dee906323aed876bed646237be0df5e))

## [1.4.0](https://github.com/vicwomg/pikaraoke/compare/v1.3.0...1.4.0) (2024-09-03)

### Features

- add a setup script ([2d0e973](https://github.com/vicwomg/pikaraoke/commit/2d0e973717892ec072afb0344a969f471e0400e9))
- create python package ([0c97670](https://github.com/vicwomg/pikaraoke/commit/0c97670bea36eb0f8affa17fd23212f64bbed6a7))
- upgrade yt-dlp on all pikaraoke runs ([fedd6ed](https://github.com/vicwomg/pikaraoke/commit/fedd6ed64e53a1e0fec4bc75368e767b57fa6b7e))

### Bug Fixes

- 287 bug: paths with spaces don't work ([f25e326](https://github.com/vicwomg/pikaraoke/commit/f25e32676066754c69f7bfb5b75b54c84ec7d866))
- modify files minimally to make it run ([168abbb](https://github.com/vicwomg/pikaraoke/commit/168abbb069412c1c2913a222623b0bfa0e5ccdf7))
- python-pygame name for apt installation ([be028ab](https://github.com/vicwomg/pikaraoke/commit/be028ab030f3a5a9e6463d9bcbabf6f957ea0dfe))
- resolve issues with commitlint attempt [#1](https://github.com/vicwomg/pikaraoke/issues/1) ([4c375e6](https://github.com/vicwomg/pikaraoke/commit/4c375e665f2333d527335e16d7db6093d96ed5a5))

### Documentation

- add conventional commits badge ([0c63c7d](https://github.com/vicwomg/pikaraoke/commit/0c63c7db4933bfe4549b19b04dc7a46a342039a6))
- rewrite README ([78df2e8](https://github.com/vicwomg/pikaraoke/commit/78df2e8bfc492c75d3befc09b777fdef8d4855fb))
