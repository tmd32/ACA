"""Fixed input lengths and SHA-256s for the two generated AC23 suites."""

FILES = {
    "plainz": {
        "r0/view.deflate": [
            68707,
            "9109f520475c024b088c5e971a269058cb8d06a985d4aa68617c955dfb68986e",
        ],
        "r1/view.deflate": [
            68706,
            "c391b17fc909ee3dfe1ea6d9631f40d776bbb44820032d148c0ab1de000987cd",
        ],
        "r2/view.deflate": [
            68710,
            "e2f40c7aa15be81a7d6e02752fa641bcbe19bd81fc35b364b18ad9e34e3d9b2d",
        ],
        "r3/view.deflate": [
            68706,
            "17cbbc01533c46983f30cc8198106aebdec3f8106459eef372d2fac0398827ae",
        ],
    },
    "gzipset": {
        "r0/view.gz": [68719, "d102571f2a6b3920389aa66dbfa1a1955f97ed8984d0a72500bbfb1fccabf757"],
        "r1/view.gz": [68718, "be72c19134d4d551147da482a2e5822a9091d892d1f9bf3a7b8d2dbbaab79069"],
        "r2/view.gz": [68722, "b1af7e08a60b0790d078b418e3284254337c1fec5002216b963f1d70ef949146"],
        "r3/view.gz": [68718, "81323f5448393880d84eeb919820c35e9d3d5373dcf40d7279c8e4065b09cb7b"],
    },
    "zipset": {
        "r0/view.zip": [68819, "fe2841b6b7aae3af1c36fa1a5d3670b668f38788269ab4c3f1c2588dbda0d1c7"],
        "r1/view.zip": [68818, "4d932fe342a2af7eff48f1be19c39649b1ba405461c3633cf2baa7568b8e6b8f"],
        "r2/view.zip": [68822, "b8054303c803dfbf82253dd377bf030226c9c270b3f7c230eb2336607591e23a"],
        "r3/view.zip": [68818, "a2ca86f2bf453cd7a7154ba165ca21bce64de4a12b069a9256b2d81c3571d140"],
    },
    "pngset": {
        "r0/view.png": [68956, "3c73a4099cd1139d828cbeadf812a3c53b1291f973ea02c592b25c5ed955e69f"],
        "r1/view.png": [68859, "dfdbfe81a26fc3db6d8d1ec44b1ad4da0059b55e28b550c20b212b6233121cbc"],
        "r2/view.png": [68899, "cd5fdeebad8ee988e3b8502fa39e6a0827e299f29f257d1f6da7a282909c060a"],
        "r3/view.png": [69567, "71e45f14f7e2bb7e23d64113f9fa3e03de7a1db9e4d93350bc729282d1f5abfd"],
    },
    "independent": {
        "r0/separate.deflate": [
            68311,
            "072078e130ca23377782901384035994c55bc42bddebfa9c3a30452bf84020c3",
        ],
        "r1/separate.deflate": [
            68526,
            "f4f20fe00e767466791feaa21ba6856b324da9359e516b5b893c30b694eef8a3",
        ],
        "r2/separate.deflate": [
            68827,
            "f9a033c8e40324a69ab37a375d0f94537dbf34f402f65ec2f15a561853a17128",
        ],
        "r3/separate.deflate": [
            68807,
            "71b7b1aff86dc09e413cd62a892e281e5b7f376d4449698fe5e808826f4cd4af",
        ],
    },
    "duplicatez": {
        "r0/same.deflate": [
            68707,
            "9109f520475c024b088c5e971a269058cb8d06a985d4aa68617c955dfb68986e",
        ],
        "r1/same.deflate": [
            68707,
            "9109f520475c024b088c5e971a269058cb8d06a985d4aa68617c955dfb68986e",
        ],
        "r2/same.deflate": [
            68707,
            "9109f520475c024b088c5e971a269058cb8d06a985d4aa68617c955dfb68986e",
        ],
        "r3/same.deflate": [
            68707,
            "9109f520475c024b088c5e971a269058cb8d06a985d4aa68617c955dfb68986e",
        ],
    },
    "stored": {
        "r0/stored.deflate": [
            57355,
            "6b168fe09e196e31ba76a15e4bef16978a2e28568c13a8519de365ecbba42189",
        ],
        "r1/stored.deflate": [
            57355,
            "5936b066137f872fef54dbc1b02225d651d05e928fdb5834d871ad9be9f7858d",
        ],
        "r2/stored.deflate": [
            57355,
            "6e5b70a9c3106d035ec3966460fd93ae4653e83e267a2b200357ef366ecc1aab",
        ],
        "r3/stored.deflate": [
            57355,
            "3e45bcec032d47a2e46f33bd2efdb1d418f347c9a73b68feaa9f9e9d57fef491",
        ],
    },
    "markers": {
        "r0/bogus.bin": [57355, "86e9384fbc547b25848453a991f2651a34be789c8a18e83d305150672e5e1e2b"],
        "r1/bogus.bin": [57355, "0f37c733dc8044b2c5d625efa62fdd62de0a140c778d6750da122ba5d8ba69e6"],
        "r2/bogus.bin": [57355, "8142ca79390b56f513a84f153194c78276c039d5877511361d4157b88c7e9845"],
        "r3/bogus.bin": [57355, "c2e6815ebe78686d9c788acde7b8d578dfd0478bca014c145d94bbc87bafae7d"],
    },
    "batch1": {
        "record-0000.bin": [
            2097152,
            "6345539a2df596ca69b895e4a05b0c8546922520377169d7e5f85c56e8946397",
        ]
    },
    "batch7": {
        "record-0000.bin": [
            299593,
            "550847c54e661de5339c5b586830d37182efa1e2a412a22726b64414ab7bad6d",
        ],
        "record-0001.bin": [
            299593,
            "858b55f5c86459df8306a085322f3c13908e69d8537e4cce502bd52bd345bb62",
        ],
        "record-0002.bin": [
            299593,
            "cad04eacc309ac260b81b7325f98b290eed611def764aacd37dc6cf90dfc51a2",
        ],
        "record-0003.bin": [
            299593,
            "3f725a2138b97935dbc6980ac56a2d8625eaa93830e6d5877b7b5d50fb8c5aa2",
        ],
        "record-0004.bin": [
            299593,
            "5d4742f7ad152c4768432402a6f90ecceaa55100ded173d826909e81c89474f0",
        ],
        "record-0005.bin": [
            299593,
            "2c210838f3889c3b0b1b8b723cb6463626773d085df1628f05d1dcbc743aea65",
        ],
        "record-0006.bin": [
            299594,
            "02ef47695f7fee73c37ff15f9346e4aad6ef9c98248d7fea3350111d68bcbb4c",
        ],
    },
    "batch8": {
        "record-0000.bin": [
            262144,
            "5113f7784bc20c1be6500498f565792a4b1e8a91f44dcc9068f8e65cda21a277",
        ],
        "record-0001.bin": [
            262144,
            "f9e79330bfd9c4260446eb5ddc68c9d74d956a99f3724bfc39bc4ae8c3a7b426",
        ],
        "record-0002.bin": [
            262144,
            "f6b9b91aa71773f7175323db9daaa457a6ca066575edb64f365be1944eeaa57e",
        ],
        "record-0003.bin": [
            262144,
            "f1c31a7777548c40027aad47670e17ce81b0156da992525e02b352bfd4fb279b",
        ],
        "record-0004.bin": [
            262144,
            "9bfe3840cb5393a389405bf79b484892206f257f9911d4392349abc915b2eb37",
        ],
        "record-0005.bin": [
            262144,
            "71daa040e38f8f6c5f1a5c8b85c3a364076a443dfca06d7d0da31c7fa04dbb80",
        ],
        "record-0006.bin": [
            262144,
            "a438ee6d667da4badacb94c35fba4344bddb557766c139d38a12b455b8f7573f",
        ],
        "record-0007.bin": [
            262144,
            "cb4274d7bed017d9879895c10a77f0afa328dd8920ba87fa5ff1621e885ddf9d",
        ],
    },
    "batch24": {
        "record-0000.bin": [
            87381,
            "09f35414b53c5584347ab4216526f35a732491ff63cd43a26870d7463a5cab7f",
        ],
        "record-0001.bin": [
            87381,
            "a44a76bdcd9189f314019611c55044df0de94e6517bdabfbad67f70f35301313",
        ],
        "record-0002.bin": [
            87382,
            "5551a098d91922f6295e194aaeac7f6da20d5ba3ded8efdf18fdf55d4e906ebd",
        ],
        "record-0003.bin": [
            87381,
            "bfb02349ddee622a197951bd100b42eb175cc3f68dd08aa5929943e71947c6f2",
        ],
        "record-0004.bin": [
            87381,
            "b65357518af47f4133708c276a8422f0cc804ef66e023939a551418a9ff9e7e2",
        ],
        "record-0005.bin": [
            87382,
            "614dfd8b433bd55172ea8029778b502ae55a8e467205e5db43c34fb4b3e1b45a",
        ],
        "record-0006.bin": [
            87381,
            "e82ef8e2aa96b3448d033f8cf8fd52ebd5cebafe74c68d1862f4fe3fa5704256",
        ],
        "record-0007.bin": [
            87381,
            "fd34e4901a2d0edc92cf382bfcc779eeddd4f31d3074344fb85b1328e9718b01",
        ],
        "record-0008.bin": [
            87382,
            "28e3910f82894ae2c531dc3a702f6ca275b2844a89760882e3063d2a9597b5b9",
        ],
        "record-0009.bin": [
            87381,
            "57bf91ed936d0963eacec118e7022e996a35640bbb36d41a8822ddafc345502c",
        ],
        "record-0010.bin": [
            87381,
            "0ed0e560227c09e21c5a1cd3ebeecc253fcb95c134a85dee8d4e036812610281",
        ],
        "record-0011.bin": [
            87382,
            "b970782f5dbf71b080e2dbff22ca76d458371b5e3fbc77362e67710fd6ac1713",
        ],
        "record-0012.bin": [
            87381,
            "359cb1ba3da1dbef5c15cd3f7438e2400cb855a20df4fdc5a614072c2ec01a64",
        ],
        "record-0013.bin": [
            87381,
            "df527c826e588e80a22be40e10c7699bc2dbe9dc7d49f7c3649e84ecc8fd8029",
        ],
        "record-0014.bin": [
            87382,
            "f403dea43f129114d06ef2f41f3baef6aa5091f4a18a5ebf1df7816fc64b83a6",
        ],
        "record-0015.bin": [
            87381,
            "66a52ac5b7f6225426ae6820ca105f1edd6d0c0052a6e147ca248ddf30fdd8b1",
        ],
        "record-0016.bin": [
            87381,
            "fa3bef397b0ee2d80c9e906c165c38c4ec925b9730d5b0185eb31b58f0a52a48",
        ],
        "record-0017.bin": [
            87382,
            "d87820df6cba31ed9f31fc0c46d61872ec3921815372d802ca05ef832806acae",
        ],
        "record-0018.bin": [
            87381,
            "d9fadf8c13f18d1f8866d09f34b577e9a0e8eba5a5f03462db7347c3f17c5db6",
        ],
        "record-0019.bin": [
            87381,
            "dd9ae9fb46b02248cdad0483ac50cc6b96b91b2946af6a78b7a55e026f619fba",
        ],
        "record-0020.bin": [
            87382,
            "13a52d2b92184a5ac2c114dc16b7031f39d60293739bc14ec350181011d5581a",
        ],
        "record-0021.bin": [
            87381,
            "6d166bda445d5120aae7f1f4a83a148fbb5cbd6254961dc95efaffd687896aad",
        ],
        "record-0022.bin": [
            87381,
            "4a6c483d847da5d2d4e32a68b2ef3e3670daa73f9eda9b88f29fa0b721fb69a2",
        ],
        "record-0023.bin": [
            87382,
            "6072d6ab9f1e1782f4e15acb3c124e7a99b3ddc3eb16ba733ad89129cf628d5b",
        ],
    },
    "batch68": {
        "record-0000.bin": [
            30840,
            "62ab08b1050bddc74b15af7c2751dbb58a9c642afe3edcb5c5f181bcfd707fd7",
        ],
        "record-0001.bin": [
            30840,
            "a158be7a18ee1d3d6b7d17cdfc7ded82ef27005c8e2a91bde8cac4c168e83181",
        ],
        "record-0002.bin": [
            30841,
            "45261994e2a91e0a40ee19ace8a0d737d8c724f6c526acb28007639e830abc41",
        ],
        "record-0003.bin": [
            30840,
            "719c766cc4e734de7177308f9788b3ad6dd2d147c1ca7d67eb895ed77e807e62",
        ],
        "record-0004.bin": [
            30841,
            "3946a78dc3d00928b41ff55a3782b9cf8e0b8c19c14b4e36d281d52ff57c0994",
        ],
        "record-0005.bin": [
            30840,
            "3ecfba6de396d8b9f9458a569072f9601bd7b5c95e21a75424341f7f652ca406",
        ],
        "record-0006.bin": [
            30841,
            "ea7eb784d7688703c90bdff1f0a5e2719426f4dfc73e325fa14ff4defd234942",
        ],
        "record-0007.bin": [
            30840,
            "1dc68d38c6a3c0a691ee55f6daa8405d2bc19dafed1c7b22e8e9f6bb22c9caa9",
        ],
        "record-0008.bin": [
            30841,
            "e404d19ce7c7f148d97c4f2bf4c7b25d0ac33ed76378804fb02f288dba529a90",
        ],
        "record-0009.bin": [
            30840,
            "aecfa9e165b847b84561f047dda2ed4d40cb4551340827c0cca929d760dd8684",
        ],
        "record-0010.bin": [
            30841,
            "c25ebd04b76b3e38443e0395a0380ca5c6dc688fc754db7129604c09a23613f3",
        ],
        "record-0011.bin": [
            30840,
            "4d401369f8550d7d3645035a26aac61753d4deeea873a6f67a7e997ea134674a",
        ],
        "record-0012.bin": [
            30841,
            "9051593f9348f6c71e9c9ee727547487b43a2194f65d43f1c20107a97ecdff95",
        ],
        "record-0013.bin": [
            30840,
            "5fe3eba8cb1b2b97019ee14716a06d48278780895e76d6314ba3e456d8d10ee6",
        ],
        "record-0014.bin": [
            30841,
            "10329b3ba29fdc94536186e234950d152912fa4fb253c21f217b0b3e74982487",
        ],
        "record-0015.bin": [
            30840,
            "ef0f845fc1b516f084d6693bf98f0fabb483bcd79e19fad99a56869492f3e2b6",
        ],
        "record-0016.bin": [
            30841,
            "88c87379d6b4a67d18a53323ae53923587980877bfb8d9888bbd7df5c5dfaa66",
        ],
        "record-0017.bin": [
            30840,
            "1fa061f3ff34ba555bf45c9b2c49fcdf299367e8081f285cfeff233fdc640127",
        ],
        "record-0018.bin": [
            30840,
            "16f8eaa06c2bcebda8e8501b3ce0d8f38e2ce35622b189585931d85efa7f1cf0",
        ],
        "record-0019.bin": [
            30841,
            "8a044e3048d4db4d5b70b9ad3220e4fcaac9e66ec7d1397f1dde48b06f547676",
        ],
        "record-0020.bin": [
            30840,
            "d0f62f0f95838263f8ce487acba32e89e3b0d972c410fce52d3b05872e71486c",
        ],
        "record-0021.bin": [
            30841,
            "46b8ca3249b295bc590d5495ec5a28916185c11ded4a1827fe11577492acc0ad",
        ],
        "record-0022.bin": [
            30840,
            "aa0f760a626a9c86489b0908d34711e224ca892263eafafa0e2c800fdd6b718c",
        ],
        "record-0023.bin": [
            30841,
            "2a1d143f8e4f89b0c988d1120cf8da799102890aa66f9ccf2d68bdf4d595aec6",
        ],
        "record-0024.bin": [
            30840,
            "f3000c83197638bea8f7bf25c9466c377cebc520a395f7aa8c83b88499c7c286",
        ],
        "record-0025.bin": [
            30841,
            "9a25f141ee719e95baf0cf81058a59de416f299e1e2f1bbd0437c8ccf9e09386",
        ],
        "record-0026.bin": [
            30840,
            "c6f28f772711b910ae99652a1ff46f1ed30bc92e94a083d5a4d946fc5f7c851c",
        ],
        "record-0027.bin": [
            30841,
            "a675e274a882f6bd45dbb447278c056105708e1aeda86626569b7d85930e2168",
        ],
        "record-0028.bin": [
            30840,
            "49427ee9a9adbe6827cc53894d7cd3877e93908f795cf67c3f9fc2390dfdfcb2",
        ],
        "record-0029.bin": [
            30841,
            "8de2712d72505d70ef5c298b7d8886bb14c481f4ffca249f8b65309cd29862bd",
        ],
        "record-0030.bin": [
            30840,
            "b88b8b28ca6e87ec1796146cd7e1198627c3afe7050392fe192e4a6f16eb3f80",
        ],
        "record-0031.bin": [
            30841,
            "51f5a6ff3cd5dd4fcd19bc19bfbdf79c41ee5693975a355119064d4ab36ad101",
        ],
        "record-0032.bin": [
            30840,
            "2aeab43b87a527c39c63c4a78f4af9f066f1e8a4bfc3374d408a62215e9a49f8",
        ],
        "record-0033.bin": [
            30841,
            "db63fb476a50717649b5c04bcedaea50aeeadf2aafb40056c5d2bc79f21a81e4",
        ],
        "record-0034.bin": [
            30840,
            "df915e94b33a8a6e48144f30d2d12c5079c8ebbd446cd7c3cb9d75406b6e10f5",
        ],
        "record-0035.bin": [
            30840,
            "7cb40e7a96a3bad0d6e6306110491d5626b7d343dd5eb3fecefdbbe7ef7a7e2a",
        ],
        "record-0036.bin": [
            30841,
            "20f6361a7ab48a8088b1f1363e4651efd4f7e93bd5a74eed0f0954fa47aca7be",
        ],
        "record-0037.bin": [
            30840,
            "3d968ca956f6fead04237c1aa5ab4f48e21f09b204641a645db971d9c66822de",
        ],
        "record-0038.bin": [
            30841,
            "e072e7fc6200c4b16931feca4c3792fa5f19ca12b66e4b73738bda440acbffdd",
        ],
        "record-0039.bin": [
            30840,
            "5d203b0770a7f0c0ead0ae53a3cff630686bc921bec50ce6dc4f6ec019bb735f",
        ],
        "record-0040.bin": [
            30841,
            "3bbfad150b37005ed03720e30979261ce004707418a80067ec8d96db6e1555aa",
        ],
        "record-0041.bin": [
            30840,
            "2d3f204e6077e9f73661c7330a1b1955d1d45298ea203d5d71883951870684bb",
        ],
        "record-0042.bin": [
            30841,
            "25bf399354be8295345ba649b70c81b31291fcbbe81aff3e5578af04e8aaa68d",
        ],
        "record-0043.bin": [
            30840,
            "f64cdf4b084a006684e22b940ac56fc293a86b51f42095c200bff431cd2449bf",
        ],
        "record-0044.bin": [
            30841,
            "34eb61b08adf1ea4362f070f468bfbc9101de57c1bce489fa94e0c5dd1d8bf52",
        ],
        "record-0045.bin": [
            30840,
            "e024fc7883f98399a5d4345c1fa1c487b5fa7ab31aeae496861a1e9e78c3289b",
        ],
        "record-0046.bin": [
            30841,
            "a70fa1387936c6b79c51ed34867b70b944cd697168f0ae07fd98bedbbe78d59f",
        ],
        "record-0047.bin": [
            30840,
            "a9090f61f0f55ba6ef20e6d963c46d5df6aeb04f9eee56619ee52dd20d343d84",
        ],
        "record-0048.bin": [
            30841,
            "8fee425c01d215fb0e80c216f58f5fa171c53643b729dc295feb8aaae802c23a",
        ],
        "record-0049.bin": [
            30840,
            "17d8ad46b5965d4c4a17d655dfe7f3cab23c23099bf731bce653160e2bb7c794",
        ],
        "record-0050.bin": [
            30841,
            "72f598e93a799fdd1c8ebdf4b485adb58126fd43759e05df7b17e78026db7708",
        ],
        "record-0051.bin": [
            30840,
            "40c927fc3f76b96b6c4fca7eeda2a72efd1e4723c0228310186269906e807ffe",
        ],
        "record-0052.bin": [
            30840,
            "b3e84b558b543381767d6ca0ca6b42501d70efd5e6cf9f7c9fce3e6dfd9b189d",
        ],
        "record-0053.bin": [
            30841,
            "35ceb09da9986449e0f9fa2dbf8f89eab7f271d14de62524b18def71b979f269",
        ],
        "record-0054.bin": [
            30840,
            "c2ad8adf180a47822e791db057ceda40d6a61472e60c2faf3b37c6ba3776b30a",
        ],
        "record-0055.bin": [
            30841,
            "3c7fcc62a261934702f13b5b517a0d61ea0e8add4b9e9e2301c5f59131fd8688",
        ],
        "record-0056.bin": [
            30840,
            "e0603036beb9ce68dade9670eb9b6969952eddbf5823bb8306441d2321aaf306",
        ],
        "record-0057.bin": [
            30841,
            "92009e9c27d6d6d60721606c7735d731f499fce00beaa7d60dc5a89eb9adfc1a",
        ],
        "record-0058.bin": [
            30840,
            "54bfceb1c38df1f7e2312597bae20737ad984c52a3640b945a3da524bc40bfa6",
        ],
        "record-0059.bin": [
            30841,
            "ea2ff0d6244b97b06632fcaf80425804f81b3dabf60f662a8677d3768560add4",
        ],
        "record-0060.bin": [
            30840,
            "3455d2f7bf6a0ab9fec69b0fefc8e60ab82615fbf8c26c6e11c6f8b2f33374c6",
        ],
        "record-0061.bin": [
            30841,
            "e42c292f7e0789f1bd1d35af3278db4f5316b1b1f87d22c69d48c2d2458a1e3b",
        ],
        "record-0062.bin": [
            30840,
            "a2be7b28b7427e4791806641a0e77e3873127cff706e809a45d4bf5c42716f3b",
        ],
        "record-0063.bin": [
            30841,
            "3ff119d25893a2200584d76881c28a06626e449154e0633f9fc52069c3517410",
        ],
        "record-0064.bin": [
            30840,
            "c265bbd90ab1e8317d00023e04be908ea070a431f92c4158e314b7f65e915984",
        ],
        "record-0065.bin": [
            30841,
            "4ae77e3558b10f02d908bde8c4c4223e382dc758f2796f360d958a24f313e328",
        ],
        "record-0066.bin": [
            30840,
            "c436fb58492d7a7cd419e0f5cb1b200b8fcf546b8b4594b07631abdfb57cf1c3",
        ],
        "record-0067.bin": [
            30841,
            "fbe39a258f3596e13d5508a8ad974c09de9f6acc7fde8735d0eaf497cd8cc025",
        ],
    },
    "batch96": {
        "record-0000.bin": [
            21845,
            "d19fe532b63fc8e34ce74d1065f31303217043f8d4f20d05ab523e3400e9b878",
        ],
        "record-0001.bin": [
            21845,
            "de2aac2b9e7c4df09904c186a600998b223e8ce160c8e7d1e24029479b0f457b",
        ],
        "record-0002.bin": [
            21846,
            "af29688d79b0298861de0f611a9a82420c6105990b7c39f98503434eaaabc5df",
        ],
        "record-0003.bin": [
            21845,
            "0af9932f88be2334a75e4be35f2fcd9cdf2ebe952f5b521a98497232ded720db",
        ],
        "record-0004.bin": [
            21845,
            "c2a5d0a65cbf72db1ebf86c05d36d1125c750e72393779d0c3c5a6e50d23fda0",
        ],
        "record-0005.bin": [
            21846,
            "60a88fb737d2187d03682d4034e79f30f8a0c5324ca7b5fdba3ff28a34201d53",
        ],
        "record-0006.bin": [
            21845,
            "44209ae2556e7f81278dcce854d10de094a4cd7174952019eba65a248d59c575",
        ],
        "record-0007.bin": [
            21845,
            "1c3977353685487d110761b4da6c2484dae031594894b73f5ea207e4a2948416",
        ],
        "record-0008.bin": [
            21846,
            "a2fea9f74ca1418adee87304d9a244a74c8c4eac81c32174aa64ab61839e087d",
        ],
        "record-0009.bin": [
            21845,
            "5121bffb23352e239cdab9ad1d1058dfd25c365095bdc9f0e88c0f705552b36d",
        ],
        "record-0010.bin": [
            21845,
            "b72c24020d41e498da4076142e049412bbd04f5e2882b090ccf21dbfbb94b071",
        ],
        "record-0011.bin": [
            21846,
            "38c1e1ed618fbc4b8f558fc2da12850d8c1ebd7084e15898004eb580fc52ee00",
        ],
        "record-0012.bin": [
            21845,
            "b4fd9160ca203ce08d880ca0b1ebf54f10cc3624f36cfb9e008a902064d28fb5",
        ],
        "record-0013.bin": [
            21845,
            "77129c6ddca4def3ab18455a0552f6e84d7e37042df1e4cd6261524e41175012",
        ],
        "record-0014.bin": [
            21846,
            "85d4d08bd139e67c3e26ae0cc28f0fccf809883bffed72c7685e12b7b7e81baf",
        ],
        "record-0015.bin": [
            21845,
            "855fc8cbc2b1b6672d0ad82bbac39d73a272fc7772066d2aa18debe16181aca0",
        ],
        "record-0016.bin": [
            21845,
            "dc343f0fba4d7f3ea12a3ea003b93ee1c48be6d6f52186c82d9760617e8a0558",
        ],
        "record-0017.bin": [
            21846,
            "c2b3c48fd430cfce431c91d59674c93e71a9778a7ed55b6bd3943e52823983d5",
        ],
        "record-0018.bin": [
            21845,
            "5f009b0d17b57ed68661ae1a88d06aec7fdf9def9385d26909ed59a907b50b8b",
        ],
        "record-0019.bin": [
            21845,
            "22a2cefc8dbb0d2b1716fa64e74ba4ff02ee6be5f45ef431831d71b47b298ace",
        ],
        "record-0020.bin": [
            21846,
            "33c6132a3ce40bfc3739452b31c59f10ce5ef36b7fc245dec5d13d38a06364bb",
        ],
        "record-0021.bin": [
            21845,
            "e729b4697e361d5a7b25fe1619d3f19b8f963926cf695a148c10cf2ae53a2472",
        ],
        "record-0022.bin": [
            21845,
            "d09b0c676a6ebb8c3be2966a59326137c3e4f7b31ddd180d84dd3690b8ad7721",
        ],
        "record-0023.bin": [
            21846,
            "b6aabfc5a8a00dd1d73255310378cb13ed7cd829ba026a9039d2eaf961b4f2fc",
        ],
        "record-0024.bin": [
            21845,
            "577a3734f9b10e7cd44776d80738403d0ec39490fc7fc5cd37598e0e124e2f2e",
        ],
        "record-0025.bin": [
            21845,
            "721da15eb843f9bed355191c80009a720820ce5e2726b6967c74a7eca2fc52a3",
        ],
        "record-0026.bin": [
            21846,
            "45eff8b935330cf661425c0986ffbf5f604b1b9d577f887129e24981ce8ae301",
        ],
        "record-0027.bin": [
            21845,
            "abb3fc1e2438b36f88217336b81a74b71c503616ca38b97158d8a16b5b591705",
        ],
        "record-0028.bin": [
            21845,
            "d97c5495df6dbe31e8d1216d71083c387925908395a69301f0099fb4f9534047",
        ],
        "record-0029.bin": [
            21846,
            "c9bda12dbd20817f023bae10d8c86290d630b0f1eb411c3be7f0ed2e9edf19db",
        ],
        "record-0030.bin": [
            21845,
            "e9ef30f479db064c25ada32ddf05e2fb423e73314525a39a1e1b27a3482c41d1",
        ],
        "record-0031.bin": [
            21845,
            "2df14b199d301250251d359c61ae9ee05366fd1b46dd957c90234009b04e32e4",
        ],
        "record-0032.bin": [
            21846,
            "91e68e463da75346e138aa77554fdc1ce6a9b6d5b9d3bca4739b1f79061d912f",
        ],
        "record-0033.bin": [
            21845,
            "128ba465cd0df82a03aec57faf761c1ea7975f2f923f41d232fa77e9952c6c5c",
        ],
        "record-0034.bin": [
            21845,
            "d561214b6b2b79e6ae9ceb8bb606c89d1270cbad8fd2a58b611f94237193f32c",
        ],
        "record-0035.bin": [
            21846,
            "ed4aafce04916f5cc7535211db1c4a44f77935284724755ee2962a2b4c633f66",
        ],
        "record-0036.bin": [
            21845,
            "4d92202fc2c6e31741a954ecc874bd1ff5365e77d1cf48ce8124a887f83d6464",
        ],
        "record-0037.bin": [
            21845,
            "3988717efa478213ea53f0f810f453bc8d6232270c36d9ec645048e9b2dba3cc",
        ],
        "record-0038.bin": [
            21846,
            "b0adc8f7753f71594881985a9394fb3fa92549cb0ed7737dc1f1caccad7175bb",
        ],
        "record-0039.bin": [
            21845,
            "a58d4002377e018b405eb3ee38e79417188142cc0030c3814002e4dbc2748450",
        ],
        "record-0040.bin": [
            21845,
            "08a70d3e389f83bb1c5bcb3fa6744c8bd2bec61b2cd4b6a82c11bc05d394bd8c",
        ],
        "record-0041.bin": [
            21846,
            "bf077c998cc1e8329aaeadce5bd7a43ef6e8c0dd1927af83de02191624c65502",
        ],
        "record-0042.bin": [
            21845,
            "547548eb796f8b42246eab679a906431ab7a5066481e2934e475f73bdcacb965",
        ],
        "record-0043.bin": [
            21845,
            "1367deab86353b136f7294ee4e3eaa05de74eb1bae3b3591fa54fed9c639a5e0",
        ],
        "record-0044.bin": [
            21846,
            "990a9c56d52e8cc2479855e6eca32b269f37ce0d2eb5332c9aa8e78587e2d489",
        ],
        "record-0045.bin": [
            21845,
            "3ce97ef00789083cfdd15ad752fb04b1bc0b6c55e54e9af2dfdb44d3022ee543",
        ],
        "record-0046.bin": [
            21845,
            "0dc1655d7b1868eda313bf2becf3ed15a9970a19a6bae7aae61304772ea06fcf",
        ],
        "record-0047.bin": [
            21846,
            "3f863f4daa7331ecababbef475b36a86e84b21452d3d816ba539a514bf4e490b",
        ],
        "record-0048.bin": [
            21845,
            "e06f5f63a36856a06b721a2c690fc4530a15b0c6f4e5e984a8226aeeecf57948",
        ],
        "record-0049.bin": [
            21845,
            "32c8186d2e768343d3e691c1e34d71ce3a3d6b1598416e1bd24497cce3712641",
        ],
        "record-0050.bin": [
            21846,
            "d01ad7d4188c1bdab3fbef37e03ccc6a8e903bdd12a330cc4bda766ff11a75cc",
        ],
        "record-0051.bin": [
            21845,
            "bc5ae01c5b178e3ddd6a2114eb3c9128424fd4c01ef59eeac188d90909c251f9",
        ],
        "record-0052.bin": [
            21845,
            "7f8a9ff4db43b59c8e61cb14677d508ad81a4add82ddfdb5d202112be6ce7e48",
        ],
        "record-0053.bin": [
            21846,
            "730cb93889a1cb657ff95db008c9fefaa37c6a63ddc5cb182d724792c837a480",
        ],
        "record-0054.bin": [
            21845,
            "9d855cee9efce88cce381393075c9e01c6f6522711ec0c2c8560f22993fd3fd4",
        ],
        "record-0055.bin": [
            21845,
            "6860905227a603fe0dfb4a549a2b78e5bd262397f9d1f10a670f99a0b77ac447",
        ],
        "record-0056.bin": [
            21846,
            "0956573f8f09d01702dcb16658e08da516bf5d38e52e3b06cd16fb35aea695ec",
        ],
        "record-0057.bin": [
            21845,
            "f0ba729eed7d20c3e4f5a2c33d29748d8dffad82a67fe168ddaf1628839c8f00",
        ],
        "record-0058.bin": [
            21845,
            "5e54df34f8cf21e9d58fcf6bebce149859bc745e8d0d2c595725e177ada8de00",
        ],
        "record-0059.bin": [
            21846,
            "104fd775e5e511d355b0c566fba7c3401cef251c0c73bf9a923f700c87c6ba41",
        ],
        "record-0060.bin": [
            21845,
            "1b923b9030cceba745968c9f5025d07f3a26c868e87ca0c457ba65f998793d1a",
        ],
        "record-0061.bin": [
            21845,
            "325267eee854f4cf54719fce633e64045f4fb3312bfc114adddea87b88b03d11",
        ],
        "record-0062.bin": [
            21846,
            "a9d4a96cab3a7c0ad69ced75f606937db78d099dd3e0ae0ec65b84ce0e623dd2",
        ],
        "record-0063.bin": [
            21845,
            "ef47abc6c348408a5b40c0c9d8a6efb91cd22b1567dd0779875f8b69df5e06b5",
        ],
        "record-0064.bin": [
            21845,
            "ffc748c5a3e16c7965d7108c8dcd826c42bc79badc71926dac955af3a80df560",
        ],
        "record-0065.bin": [
            21846,
            "0f00deb4bfb87fa5afd2ebd43e53e26751b6ff87bd462e1b68e8c34f4b21d123",
        ],
        "record-0066.bin": [
            21845,
            "499e6ed8bf259c53be28746633ee6fde0360179b813ff615e2c1158c4e89e4bb",
        ],
        "record-0067.bin": [
            21845,
            "799101b87437247507f6c001238501513b09842934c67b3e68b6cddfdb579bb1",
        ],
        "record-0068.bin": [
            21846,
            "455767c4f240d5fdd5cb5bd8d626f80cb9e84576477420cea91f633ddca5e6b0",
        ],
        "record-0069.bin": [
            21845,
            "00e4c5562366244c7a99f883d924fe66b389a4a5eae179231e0da7d8fab8568f",
        ],
        "record-0070.bin": [
            21845,
            "dd696d00f462784f72f791ec491305aac3bfcb9ec46e240b7934a0a7e82528f6",
        ],
        "record-0071.bin": [
            21846,
            "2edd1df4f3921318be6a418f15ca02720172bfea710f6ed46c49773d4de9d9ad",
        ],
        "record-0072.bin": [
            21845,
            "dc629413006adff6ce6b98c0e06736b6d4645e879ad6592b4457d24642bb1f16",
        ],
        "record-0073.bin": [
            21845,
            "b0a9657841c5e47f29c1b59a259fcf98849a6cf1befd36006ffc5a68443e9a88",
        ],
        "record-0074.bin": [
            21846,
            "f43785c1c4e13285302dbda977a64800c97b22e5fc86a03ae12eea007e01ebf9",
        ],
        "record-0075.bin": [
            21845,
            "fabfb0cd34e4941d809694bf25edec1b5015530ad3750968c2213e7a72b90092",
        ],
        "record-0076.bin": [
            21845,
            "6a4a9465ba8a042dc968daa88ab9379b79d6f483e086a14e431e5291326e75d3",
        ],
        "record-0077.bin": [
            21846,
            "4b6e12cdd34177d4f4adfe2638a4d0a47eb8a0b906e5f88d77f66c2bef3e124c",
        ],
        "record-0078.bin": [
            21845,
            "85d262299d09dd313ebacaa8e4fecf0657a56ab9940f9e832a0bf947aabb11be",
        ],
        "record-0079.bin": [
            21845,
            "426dbffbb942366813d90b02261627e9c640ce613460e6279a692f728b382217",
        ],
        "record-0080.bin": [
            21846,
            "5180f774a7e07a16b5a06b27699e1c76c967722aa0f815fc23d00951d27bde09",
        ],
        "record-0081.bin": [
            21845,
            "14733f2ac5131f7855ac43400fcc50776098cc2dcf74c860aa10bb3ca2952f0a",
        ],
        "record-0082.bin": [
            21845,
            "5c5d6cbcd244d0e806b87bf5be8a6ff0a86c34fb026350c524f3e25aec61e15c",
        ],
        "record-0083.bin": [
            21846,
            "227aa27ed492d923507fce962a158607545dd11bdb0df9381bf6e3db92b5d76d",
        ],
        "record-0084.bin": [
            21845,
            "c912b2db57a121b0d219b4461dffa0d3b97b6026e8e41f69920306bba86258e2",
        ],
        "record-0085.bin": [
            21845,
            "d9ecf4eb1fcfca9182b327d5ac4c9f4e17f5e49c9135647416d2b02cb6a480f7",
        ],
        "record-0086.bin": [
            21846,
            "5f4aaa80c6d6ace0e0d4aa3b3ac0afdee553fe331cf83a45e7845c180341fc37",
        ],
        "record-0087.bin": [
            21845,
            "594cd2a89bba29defc959ad4b47af9c1877a521cc2968d14413320566199838f",
        ],
        "record-0088.bin": [
            21845,
            "c83e00980c904e8ade54994a1896ff987d315fa8bd562d62c1f7d37a97ee5238",
        ],
        "record-0089.bin": [
            21846,
            "242e4d445bc57ae1e56cc183ccb2f729fbb8f01418ccf58e7cf991e2eabb6962",
        ],
        "record-0090.bin": [
            21845,
            "026a90f7086c4a28e58981e233784f7ab52b52a87092c9363a8e67bc058ce905",
        ],
        "record-0091.bin": [
            21845,
            "2dfedb40ea1446a33e2010c215139e3107e360372e816044968404abdd79c3c8",
        ],
        "record-0092.bin": [
            21846,
            "2d6bf09d757a9658256284d767fa4b1e94a9a99420539dcdfb1860e50e9315e3",
        ],
        "record-0093.bin": [
            21845,
            "8b42530c9a2fe5c7f06ac9ab222fcf7a388f9d534934a47fbec60e49088fe495",
        ],
        "record-0094.bin": [
            21845,
            "7fb7a959c079ae1a3b62840f85f85c60d097359bcf2acf3f01b4fe8c6a67b4d7",
        ],
        "record-0095.bin": [
            21846,
            "45da8416acfc08f727c28a51d1b4291aa4a579fc4c0ce6d369b5afd6b87d0f36",
        ],
    },
    "batch160": {
        "record-0000.bin": [
            13107,
            "8115e46529321782564f1e7f581f34ce749f08ca8915922369f9c06f8f918c38",
        ],
        "record-0001.bin": [
            13107,
            "65fd35ff7ecb990563da9a977371bc7f8ed6899cf99ba0ecb3daa76ad1fb23bd",
        ],
        "record-0002.bin": [
            13107,
            "e12bfc9174717c96f3f5fbc88ae328416f7bbb3adc8a6c52e8d54448357fe728",
        ],
        "record-0003.bin": [
            13107,
            "21536087c9d0aef117c6462d28de7c7e4a6835c8dc3f42aebedda2231bb03448",
        ],
        "record-0004.bin": [
            13108,
            "834f4c7cdbad00364ae23d71d0801ee9b86c49074c371986f6dd10db688c490d",
        ],
        "record-0005.bin": [
            13107,
            "e8abc1fb9b26bb827f4764474b6f7ce7562e6548728d944825e741be6f056aee",
        ],
        "record-0006.bin": [
            13107,
            "cef1b56cc542ae209eba35167c673de0c09993e5ed6fc64856d14ba7696d3c54",
        ],
        "record-0007.bin": [
            13107,
            "488f8517412f0a70cae0bc4c09bc3641cabefda955d97c473d49b72b77e1d69d",
        ],
        "record-0008.bin": [
            13107,
            "d43b7c832bd08d4082e9ca7e91e3c390083a46d451d4364d9ff11ed7bcc9f58d",
        ],
        "record-0009.bin": [
            13108,
            "54ada05ffb4ee6b3ef1ed6840040bbe79450305d96e2f1101f481e0946d13c4a",
        ],
        "record-0010.bin": [
            13107,
            "05a020571c98a6cfdf25c213be1a9c5f6f1ef37ed65d838aee883c1645fbbae2",
        ],
        "record-0011.bin": [
            13107,
            "d55b3eaa6f2539592dcb17984fe9f386a33610df355f104676996feea2fbc4b7",
        ],
        "record-0012.bin": [
            13107,
            "422e08d6f31d83c3cb52db262066f2035a0f7a500f36def6174f25b04f3bc2a1",
        ],
        "record-0013.bin": [
            13107,
            "d5ef59a2cf012a12db90ba98463a5c4fd487970b62a6dc208362e24c3d0c5cf6",
        ],
        "record-0014.bin": [
            13108,
            "37dc427756c5bd660a8bf14e6277da84eca36c6bcbbb2d91b2299dcf144315da",
        ],
        "record-0015.bin": [
            13107,
            "f3d834f4e16223adb0809b926439ee90ca06b88bca8e81577d7bb3515459f52b",
        ],
        "record-0016.bin": [
            13107,
            "06e6bc181b59a24865c1d1fd9604c7180d3daa3279599a1f443814fc71d8c97a",
        ],
        "record-0017.bin": [
            13107,
            "202d37fd462262ae6f238d7ca004c5074175e9f85e5156e7f06c3761ce6f40f6",
        ],
        "record-0018.bin": [
            13107,
            "b96b48b0f3c15420890c4c9e2bc68eac706dc61a8a5cb97c58f15bb7294dd2d7",
        ],
        "record-0019.bin": [
            13108,
            "d38e18949bb671f0650a04c222b666b73955679f4c68fab635735b621eecd1f1",
        ],
        "record-0020.bin": [
            13107,
            "a44a19cca5fa9d18771d01f1367355d4088feae3ffe5370ecbbde48dd91ae779",
        ],
        "record-0021.bin": [
            13107,
            "a83703814336ad7740c7556200a0a28f15b3b1bbfeed225b4ebe051d1c290532",
        ],
        "record-0022.bin": [
            13107,
            "eacc1bfeb63fe191e1ff8071fb7ff6dd1bb51313e7fb3fcd1b4fdd490999de04",
        ],
        "record-0023.bin": [
            13107,
            "b53c8f8b8b3c6a1b235c813eb3cf59580602cbd2cfb33a23b718a30d6f64b345",
        ],
        "record-0024.bin": [
            13108,
            "e018d139bf02b9727c5af0eb1065a39d69609ba76702a8d52f0272286db6fefb",
        ],
        "record-0025.bin": [
            13107,
            "1ef1d34be0dd64962a34cf2b23d111b53eecc38dc1f0907a1dd4e9099a038d61",
        ],
        "record-0026.bin": [
            13107,
            "508b9c26aae870a7192e6ba1d4a5f5f8582d3ad53ece46878d04480e06d28560",
        ],
        "record-0027.bin": [
            13107,
            "c3cba2c6d2c533d39171356abd9b9197cd0d112a40f0fe8a277cd99014b56e68",
        ],
        "record-0028.bin": [
            13107,
            "5e29eebd61d907ebf681cf63d23f8defcba14e199070c543d5035b30aabae682",
        ],
        "record-0029.bin": [
            13108,
            "76d27efa54d13a58e007fd7fbf2c861d0c4dd142a2eb6b64394ea28dc68586bf",
        ],
        "record-0030.bin": [
            13107,
            "11082474754b47affdfb745c851c0d587cac0d02a27a328af2fb62dfa5f31ad8",
        ],
        "record-0031.bin": [
            13107,
            "b85d5a2597095350035545740ffebc1b14ddbee95050da0032e5c73036a5e10f",
        ],
        "record-0032.bin": [
            13107,
            "7708ce71458260c3c6311eb2599d9682f81fc212b8257710368f65608dc688ed",
        ],
        "record-0033.bin": [
            13107,
            "ab1ffc2bec9ea05c7814b8e472e46817375ff46d6fb49f0aaa46da0b6017c286",
        ],
        "record-0034.bin": [
            13108,
            "2104924452da9c83462b1196509156b708e3915e9f46df05931dc6e4f5c527c6",
        ],
        "record-0035.bin": [
            13107,
            "a198108de974fcaf023260c927c7b7ea215df0a022eaed56a3021d067d1fc32f",
        ],
        "record-0036.bin": [
            13107,
            "fb8280fdf79b6c248fe5c008991904333f00805329d5147be8dfe6242198f32b",
        ],
        "record-0037.bin": [
            13107,
            "e4f2ede26fd1098a38f51b0840845cd67322745c09a43becd36e5652c376f1f4",
        ],
        "record-0038.bin": [
            13107,
            "15e347104f3aaa4c1551c10bd7e385e0ee0c0324b0f1f512030aa3318c4b0fc6",
        ],
        "record-0039.bin": [
            13108,
            "7e8f11d4ba2405a7982226b0982d2b779231b644ba9f9c671e53d09f9caa11d8",
        ],
        "record-0040.bin": [
            13107,
            "9aa97067dc625ef5964ca04294be07746bf37004df52a84c1f56d6d60346dad2",
        ],
        "record-0041.bin": [
            13107,
            "45eeb426b3e01093413ebd653334c52108a23d15be95ed7de35630cd3bf35ba9",
        ],
        "record-0042.bin": [
            13107,
            "1c03c6697ad0c418d996d45d7f1032c552f64fa29e6ec47f3316ba3d816b2f3d",
        ],
        "record-0043.bin": [
            13107,
            "d0409931c4fd1ff45e3029dec3a3b3047f3785a2b91b83331ec116ef1b0736ac",
        ],
        "record-0044.bin": [
            13108,
            "d11029861a2008b09e90bf67d239b5158b24a61efced2f1bbc6423d5a076bcae",
        ],
        "record-0045.bin": [
            13107,
            "35d1d3a5f2abcb6f4df2b3323badc099f4c78873a948cb98ffe2301b7174bbcb",
        ],
        "record-0046.bin": [
            13107,
            "29361a3e04a317ede87791c7c4ad0ab51cd4b8e8027ead7b91d6a55defa255c8",
        ],
        "record-0047.bin": [
            13107,
            "7ded78ab45295b0ffa6e4fef6178760b70d02c01d1f5d49b20601112ff8bc733",
        ],
        "record-0048.bin": [
            13107,
            "462d18748673e89305d2d5a38f9db0c2da55382e62488d6d71325dd666038d23",
        ],
        "record-0049.bin": [
            13108,
            "78cb45e9234ae1579fefd98c22521ec195d7b08801d28cc1885827b21cc84a96",
        ],
        "record-0050.bin": [
            13107,
            "153e046fe5f6143898d3f593bb6ecc8f21596ed251d4fc67491acbb75612f0c7",
        ],
        "record-0051.bin": [
            13107,
            "ee80fe3937bc9a3cc51407fb505dcb077b3fc224db692e6fdb0ad20b897bd441",
        ],
        "record-0052.bin": [
            13107,
            "8cbb6a8f3fb7cd9dfa0a9f6127bb534bed323020765640aa1dc6ed059061e039",
        ],
        "record-0053.bin": [
            13107,
            "1582f8a61419c18a2b9f92485217d5698066f997eb875081744930250b9cf9a9",
        ],
        "record-0054.bin": [
            13108,
            "4c61dc127f919d0256121120cc2d2acd8107b8d6aa5d4067b13aa12de10abef2",
        ],
        "record-0055.bin": [
            13107,
            "495df7d4856af227f6552174ceae8c79f345d6dbf9a919be3a39d6e46ccba655",
        ],
        "record-0056.bin": [
            13107,
            "41d03743f13bf5dba77e285d0afc283d024139e6950d29041a276adafee7ae48",
        ],
        "record-0057.bin": [
            13107,
            "358f77899efad5645c3d8353bbfbc4fa4b1104d18247eaf3e8d55ad276f54ad8",
        ],
        "record-0058.bin": [
            13107,
            "ffd28a5f831c50aaa48f6538abfcb60a73c56203f47347d9b298265ed4d6f654",
        ],
        "record-0059.bin": [
            13108,
            "e44c6127301d4901f26c37744932f455ef26632f4c8368d1f9de21666e8927f3",
        ],
        "record-0060.bin": [
            13107,
            "22fe6431c81250865956d5fd14de26518266e44c6225480177a5942e90bd6d1a",
        ],
        "record-0061.bin": [
            13107,
            "4b9d4ca29d0d971851455cf4af1119cea5905afc340d0ebfaece07493030ac41",
        ],
        "record-0062.bin": [
            13107,
            "0d8dfa5e672a82881c03989a2eccfb694eebb78ecb4a1f2905d12a3167a30776",
        ],
        "record-0063.bin": [
            13107,
            "96a6a1d2b93cc7b3df985adf9a7bcfda6f8970f8d026f02da680bdb18f87b5b0",
        ],
        "record-0064.bin": [
            13108,
            "b5581ac3bd77a62c31101bf45c00590b25288c08ea672b121927dca7b94e44e2",
        ],
        "record-0065.bin": [
            13107,
            "2a5da9f0ba0cc36720a82fb2389c95efcfac6cd8b9be23ac4b4ea8c2d32e3d6c",
        ],
        "record-0066.bin": [
            13107,
            "73fa578ada083ce6c3b5dc0484aaf258cff649c691b3165feb2510fe5d07e0cb",
        ],
        "record-0067.bin": [
            13107,
            "5effb8cf97e321bb2333f1692c084ad3d4045bb796cd570e76f94e9e8873275c",
        ],
        "record-0068.bin": [
            13107,
            "ff2f88923f5930a2992e8a176b6f531b72b7678c6492345bc6b60965fcd0c17c",
        ],
        "record-0069.bin": [
            13108,
            "698af9888c4bb30c386ac617aae312945de88d1137e7ab1735dd379252d13635",
        ],
        "record-0070.bin": [
            13107,
            "04753c8a255384a0221070e5b109c90e30330593f913a727a4ae72baac6b37fa",
        ],
        "record-0071.bin": [
            13107,
            "15e10289a0b380d4672a51f92252d24e08fe169908b19e3b8675fb4a55e1f7f7",
        ],
        "record-0072.bin": [
            13107,
            "b562af8a878be6d1d975c5b5e4792b8d2af1ad981d64cf785818651976013c7e",
        ],
        "record-0073.bin": [
            13107,
            "1d86c94ce899bd11e6363e7123b34998156eddeef6d0db484ff0093e99d4256e",
        ],
        "record-0074.bin": [
            13108,
            "d327c15fe2955408aba8974c4e6633029e3b10fa825901080b651f6afa4e92eb",
        ],
        "record-0075.bin": [
            13107,
            "a21836c69be680b4e3dab9e2ad92169e87b84e8b5eb4f7f88c1051c55f2a6cde",
        ],
        "record-0076.bin": [
            13107,
            "4484822fcfa74ea86728024b0c70b5ba118f00a5e9c896b9c8739d04dfac93ef",
        ],
        "record-0077.bin": [
            13107,
            "dbc43df96440d3795c51828c2347859f56e622088164b25f0b633208903076d2",
        ],
        "record-0078.bin": [
            13107,
            "dea8cf88e158c5ff98fb86f056960bdfd69ffd0b04c99986ff1ba85f8631318a",
        ],
        "record-0079.bin": [
            13108,
            "8d652e87b0e295674b4689fee99b5b91bb1c5a70a7fd8b124c1b87917f05ba22",
        ],
        "record-0080.bin": [
            13107,
            "0ad8ebad46c13ff880a8662e661e73b474741d40a2a9a2251706b6a1c60b95eb",
        ],
        "record-0081.bin": [
            13107,
            "453b8cb6323ce478c2ca79b019adcd0a0ac0e69f5d0f937c3488ff22a1e74d9c",
        ],
        "record-0082.bin": [
            13107,
            "146a0b297d1c07443fe1158ab476c419204e1932f662426bb6eefed3591231e9",
        ],
        "record-0083.bin": [
            13107,
            "c2eee93a54247926c12de7d11362d289cf0854656ff17444978abc89e09961e5",
        ],
        "record-0084.bin": [
            13108,
            "f2760a6d644ca90ffb49d3c4f69ef92c5af9c480633dab9ae7d8721c3fe673ff",
        ],
        "record-0085.bin": [
            13107,
            "871a7fa70b12f72a3e431080bc6a879266b6bb10ae6523d689af3f5fd3f4fc32",
        ],
        "record-0086.bin": [
            13107,
            "48882db80e2f463b2578efa5921cdfee0d90b79d6c999d0f9e09da85745c7954",
        ],
        "record-0087.bin": [
            13107,
            "36df56811059547ae37c4a14acaef90e9a3eefd265eae31b8e4161f40a72316a",
        ],
        "record-0088.bin": [
            13107,
            "24f8ffa6ef34eada4d8b760a9bf82481b2280ea46355ea7f4fc1e42ec1c5898a",
        ],
        "record-0089.bin": [
            13108,
            "765f9b6a3e9a076bc28302028f1b4df53b334a4e5eb25a78206b80fcd0b67380",
        ],
        "record-0090.bin": [
            13107,
            "4022aa859138fda2580cfbea7fbaff14c8a2d86ddae55fcd81d8e09cbca0a52b",
        ],
        "record-0091.bin": [
            13107,
            "4dc0b6b901d9dc3003a68914fb52ebe645c280501a3292dd6f5912d1edf71b19",
        ],
        "record-0092.bin": [
            13107,
            "28a23e4a5a00c0cd5ab12d17c563e12a67904db7bf5ee0dda72c2f6087521dbc",
        ],
        "record-0093.bin": [
            13107,
            "08d340e2cfe8569e8f25dc3dbf9908d3ac15352d3af36c12dce87cfb381bc75d",
        ],
        "record-0094.bin": [
            13108,
            "0907d6efa7b44151840b8e0bba85353d6a435b47cfb0c113424ae705ee222a2e",
        ],
        "record-0095.bin": [
            13107,
            "ba6098474ea91f41fca193d3f5f2b97cae43a46fa3f3bdb28cffe9c73c93d28e",
        ],
        "record-0096.bin": [
            13107,
            "39d26485769098957a4f535640efc22beea402f3e0ae93aaacd9aaf396801f93",
        ],
        "record-0097.bin": [
            13107,
            "ea967bba974d0858bf2e71fcefcca37187d1f228597cd8c9493325968d8d79ef",
        ],
        "record-0098.bin": [
            13107,
            "2214e143ae61772350e4957d8e032a50b35289575f73b64ad89acfaac59ffecf",
        ],
        "record-0099.bin": [
            13108,
            "f5ba8fa669a18861fdaa734d9b2a37e9787b09486d3b4bb6364a31c9aab41276",
        ],
        "record-0100.bin": [
            13107,
            "65af2c4a00705fa964d5c3fdfeafcf046d6dfa0bdd0630c37338e640dd464b31",
        ],
        "record-0101.bin": [
            13107,
            "167bd517eb98cd434af8d215b11e7f509e254082daf5e23fd8d643113771ec09",
        ],
        "record-0102.bin": [
            13107,
            "b61172b920ef05133e24ecf0e0fc1772ca822d945625004dd9d2ad02737d0da6",
        ],
        "record-0103.bin": [
            13107,
            "5a3d8eb6406878cfd404ae685d85c3742ac81f79f15354b3281b869566f62daa",
        ],
        "record-0104.bin": [
            13108,
            "3e1b696e75c110b0a7f81794e62d0587b89fde18b643d773ebfb44e5098e55b0",
        ],
        "record-0105.bin": [
            13107,
            "740a371d12b77aacb621b8755137831df836531910be068b374781638c6dd17f",
        ],
        "record-0106.bin": [
            13107,
            "92cc1ca7d775ff09a08f339b59c43499af53f50637b20aefddb7366ebea2c2a8",
        ],
        "record-0107.bin": [
            13107,
            "b684287cda59859b94326991b8fc0e17d18a96b89af274eea18c22f4f0f91458",
        ],
        "record-0108.bin": [
            13107,
            "03465747440436b8ff461cbf8673a49f5a33c3250c3181a062928f705a5b3c36",
        ],
        "record-0109.bin": [
            13108,
            "e2ec48e3004575ccba57e7fc078630ce0d2d0822ce4797dcbb919d67e8e8d4f4",
        ],
        "record-0110.bin": [
            13107,
            "6341668d9dcd36df3553bba25a63a443a124afff9cde8675aa5611cfbb76d1ad",
        ],
        "record-0111.bin": [
            13107,
            "37f998b223e90fec772c8a9c62cb8c7379cdd2e0bb9a6016e58646cd16166b28",
        ],
        "record-0112.bin": [
            13107,
            "b0be86cd946003d8515de4582381579c4b2e63b1c3b9b8e8415daaba570387bb",
        ],
        "record-0113.bin": [
            13107,
            "1995f6c58f41af7bfcfffe2567287368ca9842ca49ed6a1845cec14967c36d97",
        ],
        "record-0114.bin": [
            13108,
            "618956750ba3d827f4cd61c004a35c4aaf2f111af65925fc4539f9bae00a83bd",
        ],
        "record-0115.bin": [
            13107,
            "151693f529b7059ac34503d65c0c4a87981d4cd0067ba043c8718b6c15f02d3b",
        ],
        "record-0116.bin": [
            13107,
            "62c4cbe2e25aa3363cfd09d099f12d978ba3ff1d11c292840543b57ebc31dd38",
        ],
        "record-0117.bin": [
            13107,
            "95423eeaa779d15b4df83dc65892e2d83ad374b11764e0515cc50c7fc9d0dafc",
        ],
        "record-0118.bin": [
            13107,
            "68a48dca2f776d13aa0c135aefcf3c9b58fbf2c57db4940de1bf050633a89a99",
        ],
        "record-0119.bin": [
            13108,
            "b1c445a42635515008d8219b9d3894a441e39b2a5d382c87caab188b0bcb410a",
        ],
        "record-0120.bin": [
            13107,
            "a363e84c62cb8fd8592ba1a0f52ffb04d5f63f1de9e467f3f83cd527ac716e2c",
        ],
        "record-0121.bin": [
            13107,
            "7e5a803d6a3fd6bd858e3b47da303cad3fe3f47917e3e5f65484150ce5482171",
        ],
        "record-0122.bin": [
            13107,
            "898624a12b95da96b0d14ee6b0578e1fcc6be8524425062afeaff07e30ee7ad7",
        ],
        "record-0123.bin": [
            13107,
            "428fbb25403ff01b83390770d05d314ca443e96c57190e24973dde8cb747f5eb",
        ],
        "record-0124.bin": [
            13108,
            "3ccb23cf443f227dd8d6277b51d6f1a44a5484c0f91c9f339cdea22720648d4f",
        ],
        "record-0125.bin": [
            13107,
            "34ae8dca6c5d67be315f5cba9e36122dcafc4cbe9d48dc5798fc7e5a68d2862b",
        ],
        "record-0126.bin": [
            13107,
            "1ae37f65778ff8af66fe4f0b1673749978b0aff4f202cc200de471cc4488cc6f",
        ],
        "record-0127.bin": [
            13107,
            "0652f526b2e95d84ccf2e5d97dd3ca5150aa86cf9b721bf7ba8c6f410317b1bf",
        ],
        "record-0128.bin": [
            13107,
            "25ed8090f2dca69850ff7b20e1edd52b45ba7c5248b1640e734950d6e81db0fc",
        ],
        "record-0129.bin": [
            13108,
            "1d25b23fc83ce0f5c3ede0502fbbb1b3747cb4205a5655ac3370be868fb95c0f",
        ],
        "record-0130.bin": [
            13107,
            "1b1e12d04578d799b711b814b583802c88d3a376eb0f8a3924e559f56eb05bf7",
        ],
        "record-0131.bin": [
            13107,
            "b5f4cc48ef87ed975715314ecdce1ee741c37e6e53c47d353cafbeb99c771465",
        ],
        "record-0132.bin": [
            13107,
            "143809dab4da3b2fbfd54245c1bebcaf744a90baa665a9a0cc89eb7e20d4e92f",
        ],
        "record-0133.bin": [
            13107,
            "85952ff615442de4048b4361434636d06369774667fdec71480019ac642bf6d5",
        ],
        "record-0134.bin": [
            13108,
            "4fb7e310d6a68c0835b8a611cf1e122a0ff66b58bf25584b15280dcfb75be445",
        ],
        "record-0135.bin": [
            13107,
            "af33eaca9bac9548c2592c2b3805e1a913d8e9b8c64148ea9d06c3f90f695a3f",
        ],
        "record-0136.bin": [
            13107,
            "ebc587425bcd842e6a82f657fd2372d5e930c5e1db3a5bd550ea89b843b2ef77",
        ],
        "record-0137.bin": [
            13107,
            "57902dba7a90e1a4b5bdb5cad21bbe602e4fa093105d98e9d48c0409f6f8ba46",
        ],
        "record-0138.bin": [
            13107,
            "9300e1eb230d3efae8c41ffaa78f8415102abb4f87d677f8f78f787053a05bba",
        ],
        "record-0139.bin": [
            13108,
            "c73b4d96d9c89c6e5f4f515dc2570051c5cfe52fcbfcef57cb3de6ac0f53135c",
        ],
        "record-0140.bin": [
            13107,
            "39c1e87920086f3cb5b76f21c9db881282e335e9ee525baa0b08644203a5a4ad",
        ],
        "record-0141.bin": [
            13107,
            "32360185da515812c3ad1801920e972986921f263b09d8ca3a170667d8b41baf",
        ],
        "record-0142.bin": [
            13107,
            "22bcae98cbb5def5bd7c85a5be819923e24939d0eb416f3ca8f51fb87cd0c7aa",
        ],
        "record-0143.bin": [
            13107,
            "ca4062896a824b6d219846d26ff5605bf589b627462b66be2d0d034fb652b643",
        ],
        "record-0144.bin": [
            13108,
            "b9e46672f04196d0dd01b5e0290aceaec9e35029bd9b6cf8247d350ee336f3b0",
        ],
        "record-0145.bin": [
            13107,
            "22b654fbfbdfe3ead026b4fdb47a8f5665b067e2e90113c9097e164bcef37fa0",
        ],
        "record-0146.bin": [
            13107,
            "388f342802ff0614d965503261b1830976d7d08e8edc886d07c854e0b3f2078f",
        ],
        "record-0147.bin": [
            13107,
            "2cc1d4404eed9b5a6578f2819721d04e85774a6b6def5ad49f159f10108f95d0",
        ],
        "record-0148.bin": [
            13107,
            "9ba3ed66f1e77702ef76a2948e95f86e1d4bebc6139cb0975ff21b4dd39432ab",
        ],
        "record-0149.bin": [
            13108,
            "1038f01e59b6defe530412522f087dd359c5afe4ca213617943eb272c6fb6f5f",
        ],
        "record-0150.bin": [
            13107,
            "e8850d3e37d4a087d7786435b11ba91249d1fd463fc6d5e002d49e7b33ac7787",
        ],
        "record-0151.bin": [
            13107,
            "84480880c7b6cb4e633ef1e382848b646530f7322886b639d93a3674051f34cd",
        ],
        "record-0152.bin": [
            13107,
            "38e78854d6fd9f7b98b91a9d1d2871f8452c8be5dd30c090531694292c544a45",
        ],
        "record-0153.bin": [
            13107,
            "724d1e9e0f0c46ade531016fc8be6ae7af6e87b3eeb456dcb562ffce65bc2ff1",
        ],
        "record-0154.bin": [
            13108,
            "820321c6f57ba194d152caf6d1c14fed671dce72a9311078cf0c7b055acbd1e5",
        ],
        "record-0155.bin": [
            13107,
            "a54311033eed9a2aab58b51b9538cd641571c422b40d0002b9efc8dd7d7e80fd",
        ],
        "record-0156.bin": [
            13107,
            "6ce09db5f912f99d0d347af2b6867491bcb79770d57c2ca0e62d37b329fcc345",
        ],
        "record-0157.bin": [
            13107,
            "c215926eebc132497170c10da825ed2d3332beb5ae57e001ad6f2dc698b828af",
        ],
        "record-0158.bin": [
            13107,
            "be6061ff2ee5d12facfde3a1815d497a290748bac8130ac5f60d64047dda2821",
        ],
        "record-0159.bin": [
            13108,
            "c0847fc0389cbe8ffcb878929cb99221a1f59c58f9db9097402157e592c1da05",
        ],
    },
}
