# Third-party notices

Application code is GPL-3.0-only. It uses the HTTP API directly. No Karakeep implementation code is included.

Runtime distributions retain their own licenses and notices in installed Python metadata. The frozen Linux set includes HTTPX, httpcore, idna and tldextract (BSD-3-Clause), anyio, charset-normalizer, filelock, h11 and urllib3 (MIT), requests and requests-file (Apache-2.0), typing-extensions where required (PSF-2.0), and certifi (MPL-2.0). The [Public Suffix List](https://publicsuffix.org/list/) bundled with tldextract is MPL-2.0. Its source snapshot is distributed in the wheel. See the [MPL](https://mozilla.org/MPL/2.0/). Preserve upstream license files.

Container redistribution additionally includes CPython, Debian packages including OpenSSH and rsync, and their dependencies. Keep the installed copyright notices in /usr/share/doc and Python metadata, inventory exact versions per platform and make corresponding sources including any modifications available when distributing binaries. Retain the source package versions during release. Development and CI tools are separately licensed.
