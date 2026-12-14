# New Life
So what comes next for the little platform that everybody copied, but no one was willing to keep alive?
Well HP open sourced most of it before they let it go, so that means *we* get to decide! Three projects continue the spirit and user experience of webOS into the future – all of them with major progress this year!
## Community Edition
In 2012, the webOS Ports team gave us an updated Luna Launcher, with a bunch of features Palm never got around to. From 2018 onward, webOS Archive worked to restore or preserve original platform services. The community never stopped keeping webOS alive, and in 2026, **codepoet** brought it all together with the first new system image for the TouchPad in more than 15 years...

webOS Community Edition 3.1.0 launched in September of 2026 as a Doctor image that required you to reset your TouchPad. Doing so delivered updates to OpenSSH, the Linux Kernel, the Luna Launcher (with new features like icon groups, and renamable tabs), and more.

webOS CE 3.2.0 followed in November of 2026 as the first OTA (Over the Air) Update since 2011, restoring access to common email providers like Microsoft and Google, removing the HP branding, and finally bringing Emojis to the platform.
## Lunacy
Also in 2026, **codepoet** started work on refurbishing the ACL (Android Compatibility Layer) – an incomplete and misguided attempt at commercializing platform portability in 2013. That approach ported large portions of the Android platform into the webOS userspace. It became apparent that there was a better solution...

Working to deliver the Android app contract, rather than the whole environment, **codepoet** was able to port a number of Android games from that era to webOS without bringing another platform along for the ride. The Linux foundations of each gave them more in common than one might think, and with AI's help, a few popular games were able to run on the TouchPad with relative ease.

This raised the obvious question: could the webOS contract be fulfilled on Android? Since most of webOS was just web technologies, the answer was obviously affirmative. Lunacy updates the Mojo and Enyo platforms to work on Chromium, provides a faithful webOS Launcher (AndroidLuna), and bundles qemu for PDK application portability. The result is a reasonably complete webOS experience on almost any Android device.
## LuneOS

The original rescue effort, LuneOS rose from the pile of OSS bits that HP briefly called "Open webOS", working for more than a decade to re-imagine webOS independent of the Palm/HP hardware. With releases going back to 2014's Alpha, and carrying coffee-themed codenames over the years since then, LuneOS has repeatedly re-based on LG's webOSE (Open Source Edition) offerings, keeping pace with what they shared with the community as they expanded webOS for the TV and other platforms.

Although LuneOS still works on the TouchPad, the most exciting thing about it is the ability to run on newer and better hardware! When LG stopped publishing to open source, things got increasingly challenging for the small team of developers still working on LuneOS, but 2026 changed things there too.

Accelerated by AI, **Herrie** was able to increase the pace of adaptation and fixes, dramatically accelerating their progress. LuneOS is close to fully functional as a daily-driveable smart phone, with a large swath of webOS and Android apps supported. As the year closes, 28 modern smart phones and tablets are supported, with another 6 under active development.