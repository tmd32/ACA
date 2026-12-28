"""Prepare complete, unmodified wheel and source archives as opaque input bytes.

Freeze the highest stable numeric version with both artifacts published before
each UTC cutoff. Never install a distribution, import it, or unpack its contents.
See docs/PUBLIC-0.26.md for provenance, selection details and usage terms.
"""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from . import fetch_texts as online
from . import text_inputs as checks

CUTOFFS = ("2024-01-01", "2024-05-01", "2024-09-01", "2025-01-01")
GROUPS = ("sdists", "wheels")
INDIVIDUAL = "individual"
BASE = "https://files.pythonhosted.org/packages/"
# PyPI release metadata. Each version has a source and wheel entry, in this order.
# Fields are size, SHA-256, host path identifier, and original publication time.
PROJECTS = {
    "packaging": (
        (
            "23.2",
            (
                146714,
                "048fb0e9405036518eaaf48a55953c750c11e1a1b68e0dd1a9d62ed0c092cfc5",
                "fb2b9b9c33ffed44ee921d0967086d653047286054117d584f1b1a7c22ceaf7b",
                "2023-10-01T13:50:05.279748Z",
            ),
            (
                53011,
                "8c491190033a9af7e1d931d0b5dacc2ef47509b34dd0de67ed209b5203fc88c7",
                "ec1a610693ac4ee14fcdf2d9bf3c493370e4f2ef7ae2e19217d7a237ff42367d",
                "2023-10-01T13:50:03.745708Z",
            ),
        ),
        (
            "24.0",
            (
                147882,
                "eb82c5e3e56209074766e6885bb04b8c38a0c015d0a30036ebe7ece34c9989e9",
                "eeb5b43a27ac7472e1818c4bafd44430e69605baefe1f34440593e0332ec8b4d",
                "2024-03-10T09:39:28.330391Z",
            ),
            (
                53488,
                "2ddfb553fdf02fb784c234c7ba6ccc288296ceabec964ad2eae3777778130bc5",
                "49df1fceb2f8900f8639e278b056416d49134fb8d84c5942ffaa01ad34782422",
                "2024-03-10T09:39:25.947088Z",
            ),
        ),
        (
            "24.1",
            (
                148788,
                "026ed72c8ed3fcce5bf8950572258698927fd1dbda10a5e981cdf0ac37f4f002",
                "516550db4dda066951078f0a96cf12f4b9ada6e4b811516bf0262c0f4f7064d4",
                "2024-06-09T23:19:24.956008Z",
            ),
            (
                53985,
                "5b8f2217dbdbd2f7f384c41c628544e6d52f2d0f53c6d0c3ea61aa5d1d7ff124",
                "08aacc0199a5f0ad350994d660967a8efb233fe0416e4639146c089643407ce6",
                "2024-06-09T23:19:21.909058Z",
            ),
        ),
        (
            "24.2",
            (
                163950,
                "c228a6dc5e932d346bc5739379109d49e8853dd8223571c7c5b55260edc0b97f",
                "d06368dbb6eb2de9cb10ee4c9c14a0148804425e13c4fb20d61cce69f53106da",
                "2024-11-08T09:47:47.202367Z",
            ),
            (
                65451,
                "09abb1bccd265c01f4a3aa3f7a7db064b36514d2cba19a2f694fe6150451a759",
                "88efeb23f262cca3c0c4eb7ab1933c3b1f03d021f2c48f54763065b6f0e321be",
                "2024-11-08T09:47:44.722583Z",
            ),
        ),
    ),
    "pip": (
        (
            "23.3.2",
            (
                2132244,
                "7fd9972f96db22c8077a1ee2691b172c8089b17a5652a44494a9ecb0d78f9149",
                "b7066b1ad0ae8f97d7a0d6f6ad640db10780578999e647a9593512ceb6f06469",
                "2023-12-17T13:05:07.339911Z",
            ),
            (
                2109393,
                "5052d7889c1f9d05224cd41741acb7c5d6fa735ab34e339624a614eaaa7e7d76",
                "15aa3f4c7bcee2057a76562a5b33ecbd199be08cdb4443a02e26bd2c3cf6fc39",
                "2023-12-17T13:05:02.424947Z",
            ),
        ),
        (
            "24.0",
            (
                2132709,
                "ea9bd1a847e8c5774a5777bb398c19e80bcd4e2aa16a4b301b718fe6f593aba2",
                "94596638090c25e9bc4ce0c42817b5a234e183872a1129735a9330c472cc2056",
                "2024-02-03T09:53:18.999959Z",
            ),
            (
                2110226,
                "ba0d021a166865d2265246961bec0152ff124de910c5cc39f1156ce3fa7c69dc",
                "8a6a19e9fe04fca059ccf770861c7d5721ab4c2aebc539889e97c7977528a53b",
                "2024-02-03T09:53:09.575683Z",
            ),
        ),
        (
            "24.2",
            (
                1922041,
                "5b5e490b5e9cb275c879595064adce9ebd31b854e3e803740b72f9ccf34a45b8",
                "4d87fb90046e096a03aeab235e139436b3fe804cdd447ed2093b0d70eba3f7f8",
                "2024-07-28T22:40:55.693563Z",
            ),
            (
                1815170,
                "2cd581cf58ab7fcfca4ce8efa6dcacd0de5bf8d0a3eb9ec927e07405f4d9e2a2",
                "d45590db48d85f7689ec6f81c0db0622d704306c5284850383c090e6c7195a5c",
                "2024-07-28T22:40:52.861835Z",
            ),
        ),
        (
            "24.3.1",
            (
                1931073,
                "ebcb60557f2aefabc2e0f918751cd24ea0d56d8ec5445fe1807f1d2109660b99",
                "f4b1b422acd212ad7eedddaf7981eee6e5de085154ff726459cf2da7c5a184c1",
                "2024-10-27T18:35:56.354803Z",
            ),
            (
                1822182,
                "3790624780082365f47549d032f3770eeb2b1e8bd1f7b2e02dace1afa361b4ed",
                "ef7d500c9ad20238fcfcb4cb9243eede163594d7020ce87bd9610c9e02771876",
                "2024-10-27T18:35:53.067053Z",
            ),
        ),
    ),
    "pytest": (
        (
            "7.4.4",
            (
                1357116,
                "2cf0005922c6ace4a3e2ec8b4080eb0d9753fdc93107415332f50ce9e7994280",
                "801f9d8e98e4133ffb16c90f3b405c43e38d3abb715bb5d7a63a5a684f7e46a3",
                "2023-12-31T12:00:18.035128Z",
            ),
            (
                325287,
                "b090cdf5ed60bf4c45261be03239c2c1c22df034fbffe691abe93cd80cea01d8",
                "51fff6e8b8f39e08547faece4bd80f89d5a8de68a38b2d179cc1c4490ffa3286",
                "2023-12-31T12:00:13.963462Z",
            ),
        ),
        (
            "8.2.0",
            (
                1422883,
                "d507d4482197eac0ba2bae2e9babf0672eb333017bcedaa5fb1a3d42c1174b3f",
                "099d78b3785134306efe9329f40815af45b9215068d6ae4747ec0bc91ff1f4aa",
                "2024-04-27T23:34:55.027544Z",
            ),
            (
                339229,
                "1733f0620f6cda4095bbf0d9ff8022486e91892245bb9e7d5542c018f612f233",
                "c4436b1debd95ecdf001bc46789a933f658da3f9738c65f32db3f4e8f2a4ca97",
                "2024-04-27T23:34:52.413219Z",
            ),
        ),
        (
            "8.3.2",
            (
                1439314,
                "c132345d12ce551242c87269de812483f5bcc87cdbb4722e48487ba194f9fdce",
                "b48c9862305bdcd6020bc7b45b1b5e7397a6caf1a33d3025b9a003b39075ffb2",
                "2024-07-25T10:40:00.159727Z",
            ),
            (
                341802,
                "4ba08f9ae7dcf84ded419494d229b48d0903ea6407b030eaec46df5e6a73bba5",
                "0ff9cf155cf32ca7d6fa3601bc4c5dd19086af4b320b706919d48a4c79081cf9",
                "2024-07-25T10:39:57.834853Z",
            ),
        ),
        (
            "8.3.4",
            (
                1445919,
                "965370d062bce11e73868e0335abac31b4d3de0e82f4007408d242b4f8610761",
                "053530e0d83068951d90a01852cb1cef56e5d8a09d20c7f511634cc2f7e0372a",
                "2024-12-01T12:54:25.980064Z",
            ),
            (
                343083,
                "50e16d954148559c9a74109af1eaf0c945ba2d8f30f0a3d3335edde19788b6f6",
                "119276a1c94d3afee238333bc0a42b82935dd8f9cf8ce9e336ff87ee14d9e1cf",
                "2024-12-01T12:54:19.735286Z",
            ),
        ),
    ),
    "setuptools": (
        (
            "69.0.3",
            (
                2219609,
                "be1af57fc409f93647f2e8e4573a142ed38724b8cdd389706a867bb4efcf1e78",
                "fcc9b146ca195403e0182a374e0ea4dbc69136bad3cd55bc293df496d625d0f7",
                "2023-12-23T15:09:14.811404Z",
            ),
            (
                819530,
                "385eb4edd9c9d5c17540511303e39a147ce2fc04bc55289c322b9e5904fe2c05",
                "553a5121b58b578a598b269537e09a316ad2a94fdd561a2c6eb75cd68578cc6b",
                "2023-12-23T15:09:09.719306Z",
            ),
        ),
        (
            "69.5.1",
            (
                2291314,
                "6c1fccdac05a97e598fb0ae3bbed5904ccb317337a51139dcd51453611bbb987",
                "d64fb10f707e14ef7de524fe1f8988a294fb262a29c9b5b12275c7e188864aed",
                "2024-04-13T21:06:28.589371Z",
            ),
            (
                894566,
                "c636ac361bc47580504644275c9ad802c50415c7522212252c033bd15f301f32",
                "f72913965af254e3373bceae8fb9a0e6ea0d0e571171b80d6646932131d6439b",
                "2024-04-13T21:06:23.256028Z",
            ),
        ),
        (
            "74.0.0",
            (
                1389536,
                "a85e96b8be2b906f3e3e789adec6a9323abf79758ecfa3065bd740d81158b11e",
                "6a218fd457d5a979109603e0e460c73177c3a9b6b7abcd136d0146156da95895",
                "2024-08-27T19:17:48.692401Z",
            ),
            (
                1301729,
                "0274581a0037b638b9fc1c6883cc71c0210865aaa76073f7882376b641b84e8f",
                "dfb5168cec9a10bf93b60b8f9af7f4e61d526e31e1aad8b9be0e30837746d700",
                "2024-08-27T19:17:46.806995Z",
            ),
        ),
        (
            "75.6.0",
            (
                1337429,
                "8199222558df7c86216af4f84c30e9b34a61d8ba19366cc914424cdbd28252f6",
                "4354292f26c208734e9a7f067aea4a7e282c080750c4546559b58e2e45413ca0",
                "2024-11-20T18:16:13.378469Z",
            ),
            (
                1224032,
                "ce74b49e8f7110f9bf04883b730f4765b774ef3ef28f722cce7c273d253aaf7d",
                "552147d163f615df1d30c094f6c8bbb353619274edccf0327b185cc2493c2c33",
                "2024-11-20T18:16:10.861244Z",
            ),
        ),
    ),
    "urllib3": (
        (
            "2.1.0",
            (
                263900,
                "df7aa8afb0148fa78488e7899b2c59b5f4ffcfa82e6c54ccb9dd37c1d7b52d54",
                "36dda6b232f449e1bc71802a5b7950dc3675d32c6dbc2a1bd6d71f065551adb6",
                "2023-11-13T12:29:45.049388Z",
            ),
            (
                104579,
                "55901e917a5896a349ff771be919f8bd99aff50b79fe58fec595eb37bbc56bb3",
                "9694c31f58c7a7f470d5665935262ebd7455c7e4c7782eb525658d3dbf4b9403",
                "2023-11-13T12:29:42.719227Z",
            ),
        ),
        (
            "2.2.1",
            (
                291020,
                "d0570876c61ab9e520d776c38acbbb5b05a776d3f9ff98a5c8fd5162a444cf19",
                "7a507fd50a27caa0652cd4caf224aa87741ea41d3265ad13f010886167cfcc79",
                "2024-02-18T03:55:57.539422Z",
            ),
            (
                121067,
                "450b20ec296a467077128bff42b73080516e71b56ff59a60a02bef2232c4fa9d",
                "a273a68704750a7679d0b6d3ad7aa8d4da8e14e151ae82e6fee774e6e0d05ec8",
                "2024-02-18T03:55:54.704486Z",
            ),
        ),
        (
            "2.2.2",
            (
                292266,
                "dd505485549a7a552833da5e6063639d0d177c04f23bc3864e41e5dc5f612168",
                "436dfa469ae21497ddc8bc93e5877702dca7cb8f911e337aca7452b5724f1bb6",
                "2024-06-17T13:40:11.401496Z",
            ),
            (
                121444,
                "a448b2f64d686155468037e1ace9f2d2199776e17f0a46610480d311f73e3472",
                "ca1c89ffc63a9605b583d5df2be791a27bc1a42b7c32bab68d3c8f2f73a98cd4",
                "2024-06-17T13:40:07.795777Z",
            ),
        ),
        (
            "2.3.0",
            (
                307268,
                "f8c5449b3cf0861679ce7e0503c7b44b5ec981bec0d1d3795a07f1ba96f0204d",
                "aa63e53da845320b757bf29ef6a9062f5c669fe997973f966045cb019c3f4b66",
                "2024-12-22T07:47:30.032123Z",
            ),
            (
                128369,
                "1cee9ad369867bfdbbb48b7dd50374c0967a0bb7710050facf0dd6911440e3df",
                "c8194ec628951a74043532ca2cf5d97b7b14863931476d117c471e8e2b1eb39f",
                "2024-12-22T07:47:28.074156Z",
            ),
        ),
    ),
}


def distributions(group):
    """Join filenames to a fully pinned host path, never a mutable package index."""
    if group not in GROUPS:
        raise ValueError("Unknown distribution family")
    wheel = group == "wheels"
    suffix = "-py3-none-any.whl" if wheel else ".tar.gz"
    tag = "wh" if wheel else "sd"
    result = {}
    for name, releases in PROJECTS.items():
        for k, (version, source, binary) in enumerate(releases):
            n, digest, path, uploaded = binary if wheel else source
            filename = name + "-" + version + suffix
            result[tag + name + str(k)] = dict(
                project=name,
                version=version,
                cutoff=CUTOFFS[k],
                uploaded=uploaded,
                suite=group,
                family=tag + name,
                name=filename,
                size=n,
                sha256=digest,
                url=BASE + "/".join((path[:2], path[2:4], path[4:], filename)),
            )
    return result


def singles():
    return {k: v for suite in GROUPS for k, v in distributions(suite).items()}


def groups(suite):
    ids = {}
    for key, row in distributions(suite).items():
        ids.setdefault(row["family"], []).append(key)
    return {k: tuple(v) for k, v in ids.items()}


def manifests(suite):
    docs = singles()
    batches = {k: (k,) for k in docs} if suite == INDIVIDUAL else groups(suite)
    return {
        group: {docs[k]["name"]: [docs[k]["size"], docs[k]["sha256"]] for k in keys}
        for group, keys in batches.items()
    }


def prepare(destination, *, downloads=None, fetch=False, select="all"):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    if (downloads is not None) == bool(fetch):
        raise ValueError("Choose offline inputs or an explicit download")
    if select != "all" and select not in GROUPS:
        raise ValueError("Unknown collection")
    with TemporaryDirectory(dir=destination.parent, prefix="aca-distributions-") as stage:
        target = Path(stage) / "checked"
        target.mkdir()
        for suite in GROUPS if select == "all" else (select,):
            for row in distributions(suite).values():
                name, n, h = row["name"], row["size"], row["sha256"]
                blob = (
                    online._download((row["url"],), name, n, h)
                    if fetch
                    else checks._read(downloads, name, n, h)
                )
                with (target / name).open("xb") as stream:
                    stream.write(blob)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        target.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--downloads", type=Path)
    source.add_argument("--fetch", action="store_true")
    parser.add_argument("--select", choices=("all", *GROUPS), default="all")
    args = parser.parse_args()
    prepare(args.destination, downloads=args.downloads, fetch=args.fetch, select=args.select)


if __name__ == "__main__":
    main()
