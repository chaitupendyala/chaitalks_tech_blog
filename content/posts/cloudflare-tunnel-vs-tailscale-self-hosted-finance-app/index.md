---
title: "Cloudflare Tunnel vs Tailscale: Why My Finance App Switched"
date: 2026-12-15
draft: false
description: "Why I moved my self-hosted expense tracker from Cloudflare Tunnel to Tailscale, how Tailscale and WireGuard keep it private, and how the setup works."
summary: "Arthaśāstṛ, my self-hosted expense tracker, used to be reachable through a Cloudflare Tunnel. Now it lives on a private Tailscale network, so HTTPS ends on my own Raspberry Pi and no company sits in the middle able to read my bank data. Here's why I switched, how Tailscale works, and what the setup looks like."
keywords:
  - "Cloudflare Tunnel vs Tailscale"
  - "Tailscale self-hosted app"
  - "how Tailscale works"
  - "Tailscale Serve HTTPS"
  - "Raspberry Pi Tailscale"
  - "self-hosted expense tracker"
  - "WireGuard"
categories:
  - "side-projects"
tags:
  - "tailscale"
  - "cloudflare"
  - "wireguard"
  - "raspberry-pi"
  - "self-hosted"
  - "privacy"
  - "security"
  - "personal-finance"
  - "side-project"
cover:
  image: "arthasastra-android-home.jpg"
  alt: "Arthaśāstṛ Android app home screen showing a month's spending by category (demo data)"
  relative: true
  hidden: true
---

A few days ago I wrote about [building Arthaśāstṛ, my self-hosted expense tracker on a Raspberry Pi with Plaid and Rust](/posts/self-hosted-expense-tracker-raspberry-pi-plaid-rust/). This is part two, and it's about one change: I took Cloudflare out of the path between my phone and my money.

In the first version, I reached the app from outside my home through a **Cloudflare Tunnel**, with **Cloudflare Access** in front of it. It worked well, and it's a solid setup. But the more I thought about what was flowing through it, the less I liked one detail. So I moved the whole thing to **Tailscale**.

Here's what I changed, why I changed it, how Tailscale works under the hood, and why I'm comfortable trusting it with my bank data.

## The Problem with My Cloudflare Tunnel Setup

Cloudflare Tunnel is genuinely clever. A small program called `cloudflared` runs next to your app and opens an **outbound** connection to Cloudflare. Visitors go to a hostname like `artha.example.com`, Cloudflare receives the request, and sends it down that tunnel to your server. You never open a port on your router, and your home IP address stays hidden.

The catch is in how the HTTPS part works. When my phone opened the app, its HTTPS connection was with **Cloudflare**, not with my Pi. Cloudflare presents its own certificate to visitors (its docs call this the [edge certificate](https://developers.cloudflare.com/ssl/concepts/)), decrypts the request at its edge, applies things like Access, and then forwards it through the tunnel.

That's how Cloudflare can offer a login page, a firewall and caching in front of your app: it has to be able to read the traffic to do any of that. For most websites, that's a great trade. For an app whose whole job is showing my balances, my salary and every card transaction, it means there's a moment where my data sits decrypted on someone else's servers.

To be clear, I don't think Cloudflare is reading my transactions. They have every reason not to, and they publish transparency reports about the legal requests they get. But "they won't" isn't the same as "they can't". Any company that can see the data can be breached, can make a mistake, or can be legally compelled to hand it over. I built Arthaśāstṛ specifically so my financial data lives on hardware I own, and having a third party able to see it in transit undercut that.

What I wanted instead was simple: **the encryption should start on my phone and end on my Pi**, with nobody in between able to read it.

## Why Tailscale

[Tailscale](https://tailscale.com) builds a private network (a "tailnet") between your own devices. My Pi and my phone each run Tailscale, they're signed in to the same account, and they can talk to each other directly, from anywhere, as if they were on the same Wi-Fi. Nothing is exposed to the public internet at all.

The part that sold me: traffic between my devices is encrypted with keys that **never leave those devices**. Tailscale the company helps devices find each other, but it can't decrypt what they send. And on top of that, the app's HTTPS now ends on the Pi itself, not on anyone's edge server.

Here's the before and after:

```text
Before (Cloudflare Tunnel):
  Phone --HTTPS--> Cloudflare edge --tunnel--> cloudflared on the Pi --> app
                   (TLS ends here,
                    Access login,
                    request readable)

After (Tailscale):
  Phone ==WireGuard (HTTPS inside)==> Pi: Tailscale Serve --> app on 127.0.0.1
                                         (TLS ends here, on my hardware)
```

## How Tailscale Works

If you've used a traditional VPN, you might picture every device connecting to one central server that forwards everything. Tailscale doesn't work that way. Its own write-up, [How Tailscale works](https://tailscale.com/blog/how-tailscale-works), is worth reading in full, but here's the high-level picture.

### WireGuard underneath

Every connection in a tailnet is a [WireGuard](https://www.wireguard.com) tunnel. WireGuard is a modern, small VPN protocol built on well-studied cryptography: Curve25519 for key exchange and ChaCha20-Poly1305 for encryption. Each device has its own private key, which it generates and keeps locally, and a matching public key it can share freely.

### The control plane only swaps public keys

The hard part of WireGuard is the bookkeeping: every device needs every other device's public key and current address. That's what Tailscale's **coordination server** does. Each device uploads its public key, and downloads the public keys and addresses of the devices it's allowed to reach.

The [coordination server doesn't route your traffic](https://tailscale.com/docs/concepts/control-data-planes). In Tailscale's own words about device keys: "the private key never, ever leaves its node." So the server knows *which* devices exist and who may talk to whom, but it never holds the keys needed to read what they say to each other. Logging in is handed off to an identity provider like Google or GitHub, so Tailscale doesn't store a password for you either.

### The data plane is a mesh

Once devices have each other's keys, they talk **directly**, peer to peer. That's the data plane, and it's a mesh, not a hub. My phone on mobile data and my Pi at home connect straight to each other.

Getting two devices behind home routers and carrier NAT to connect directly is the clever bit. Tailscale uses NAT traversal techniques (the same family of tricks video calls use) so neither side has to open a port. My router has no port forwarding at all.

### DERP relays only forward encrypted packets

Sometimes a direct connection just isn't possible, like on a strict corporate or hotel network. Then traffic falls back to a **DERP** relay (Designated Encrypted Relay for Packets) run by Tailscale. The important detail is in the [DERP docs](https://tailscale.com/docs/reference/derp-servers): a DERP server "blindly forwards already-encrypted traffic," and because private keys never leave your devices, "it's impossible for a DERP server to decrypt your traffic."

So even in the worst case, Tailscale's servers see encrypted packets going between two of my devices, and nothing more.

### Access rules and names

Two more things make it pleasant to use:

- **Access control lists (ACLs).** Rules about which device may reach which are set centrally and pushed to every device, and each device enforces them itself on incoming traffic.
- **MagicDNS.** Every device gets a stable name like `my-pi.my-tailnet.ts.net`, so I never deal with IP addresses.

## What I Changed in Arthaśāstṛ

The code changes were smaller than you'd think, because the app itself doesn't know or care about Tailscale. Everything is in the [Arthasastra repo](https://github.com/chaitupendyala/Arthasastra).

### Removed: the tunnel

The `cloudflared` service is gone from `docker-compose.yml`, along with the tunnel token and the Cloudflare hostnames in `.env.example`. There's no Cloudflare Access application in front of the app anymore. The app and the ntfy notification server now just run in Docker Compose and listen locally.

### Added: Tailscale Serve with HTTPS on the Pi

On the Pi, I installed Tailscale, turned on **MagicDNS** and **HTTPS Certificates** in the Tailscale admin console, and used [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve) to share the app and the notification server with my tailnet:

```sh
sudo tailscale serve --bg --https=443  http://127.0.0.1:8090   # the app
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8091   # notifications
```

Serve is a small reverse proxy built into Tailscale. It takes HTTPS requests from devices on my tailnet and passes them to the app on `127.0.0.1`. It's private to the tailnet. (Its sibling, Tailscale Funnel, is the one that publishes things to the public internet, and I'm not using it.)

The certificate is a real Let's Encrypt certificate for the Pi's `ts.net` name. According to [Tailscale's HTTPS docs](https://tailscale.com/docs/how-to/set-up-https-certificates), the certificate's private key is "generated and stored locally on your machine and Tailscale never sees them." So the TLS connection really does end on the Pi.

You might ask why I bother with HTTPS when WireGuard already encrypts everything. A few reasons:

- **Plaid needs it.** OAuth banks like Chase redirect back to an `https://` address, and Plaid won't accept anything else. The redirect now goes to the Pi's `ts.net` address, which only my own devices can reach.
- **Secure cookies.** With an `https` public address, the app's sign-in cookies switch to HTTPS-only.
- **Defense in depth.** The Android app refuses plain HTTP entirely, so even a misconfiguration can't make it send my password in the clear.

### Pointed everything at the new address

In `.env`, `ARTHA_PUBLIC_URL` is now the Pi's `ts.net` address, and `NTFY_PUBLIC_URL` is the same address on port 8443. Notification links and the Plaid OAuth return address all follow from those.

### A native Android app

Alongside the move, I built a native Android app for Arthaśāstṛ, with home-screen widgets. Without a Cloudflare Access login page in front of the server, it simply talks to the Pi's `ts.net` address and signs in with its own username and password, getting back a token it sends on every request.

{{< image-row >}}
arthasastra-android-setup.jpg | Arthaśāstṛ Android app first-run settings screen asking for the server's Tailscale address, username and password
arthasastra-android-home.jpg | Arthaśāstṛ Android app home screen with spending by category and upcoming bills (demo data)
{{< /image-row >}}

On my phone, Tailscale is set as Android's **Always-on VPN**, so notifications keep arriving. Only traffic to my own devices goes through Tailscale; everything else on the phone goes out normally.

## How Secure Is This Setup?

Here's who can see what now:

- **Someone on the same coffee shop Wi-Fi** sees WireGuard packets. Nothing to read.
- **My mobile carrier or ISP** sees the same thing.
- **Tailscale's coordination server** knows my devices, their public keys and the rules between them. It never sees my traffic or my private keys.
- **A DERP relay**, if one is ever used, forwards encrypted packets it can't decrypt.
- **The open internet** sees nothing. There's no public hostname, and no port open on my router.
- **My Pi** is the only place the data is ever decrypted, and on disk it's still in an encrypted SQLCipher database.

That doesn't mean there's nothing left to trust, so here's my honest list.

### The coordination server is still trusted for keys

Because the coordination server hands out public keys, a malicious or compromised Tailscale could, in theory, quietly add a device of its own to my tailnet. [Tailnet Lock](https://tailscale.com/kb/1226/tailnet-lock) closes that gap: every new device's key has to be signed by a key on one of my own trusted devices, and my devices refuse peers without a valid signature. I'd recommend turning it on for anything sensitive. If you'd rather not depend on Tailscale's servers at all, [Headscale](https://github.com/juanfont/headscale) is an open-source, self-hosted coordination server.

### Your login is the front door

Anyone who can sign in to my Tailscale account can add a device to my tailnet. So the identity provider account behind it needs a strong password and two-factor sign-in. On top of that, Arthaśāstṛ still has its own username and password, hashed with Argon2id, so being on the tailnet alone doesn't get you in.

### Machine names show up in a public log

Every public TLS certificate is recorded in the Certificate Transparency log, and that includes the full name of the device. Tailscale's docs warn about this directly: don't enable HTTPS if your machine names contain anything sensitive. Name your Pi something boring.

### Plaid still sees transactions

This didn't change. Plaid delivers my transactions from the banks, so it sees them. What changed is that nobody else in the path to my phone does.

### A couple of smaller notes

- On my home Wi-Fi, Docker still publishes the app on a local port, which is handy during setup. If you want Tailscale to be the only way in, bind those ports to `127.0.0.1` in `docker-compose.yml`.
- If you use the ntfy app on an iPhone, the bundled config relays a content-free "check for new messages" ping through ntfy.sh, because iPhones can only be woken through Apple's servers. The message itself is still fetched from the Pi. You can remove that line if you only use Android.

## The Trade-offs

Tailscale isn't free of downsides:

- **Every device needs Tailscale.** I can't open the app from a random computer at a friend's place. For a finance app, I consider that a feature.
- **It's not for public websites.** If you want strangers to reach something, a Cloudflare Tunnel is still the right tool. In fact, this blog runs on Cloudflare. The question is just whether a third party needs to read the traffic, and for my bank data the answer is no.
- **The phone needs the VPN on.** An always-on VPN slot is taken by Tailscale.

## Setting It Up Yourself

The short version, if you're running Arthaśāstṛ or any self-hosted app on a Pi:

1. Install Tailscale on the server with `curl -fsSL https://tailscale.com/install.sh | sh`, then `sudo tailscale up`.
2. In the Tailscale admin console, turn on **MagicDNS** and **HTTPS Certificates**.
3. Share your app with `tailscale serve`, as above. `tailscale status` shows your server's name.
4. Point your app's public URL at `https://<pi-name>.<your-tailnet>.ts.net`.
5. Install Tailscale on your phone, sign in to the same account, and set it as the always-on VPN on Android.
6. Turn on Tailnet Lock and two-factor sign-in.

The [Arthasastra README](https://github.com/chaitupendyala/Arthasastra) walks through every step, including Plaid and notifications, and the Android app's APK is on the releases page.

## FAQ

### Can Cloudflare see traffic that goes through a Cloudflare Tunnel?

For a public hostname, yes, technically. The visitor's HTTPS connection ends at Cloudflare's edge, which decrypts the request before sending it through the tunnel to your server. That's what lets Cloudflare offer Access, a firewall and caching. I don't think Cloudflare reads it, but it is able to.

### Can Tailscale see my traffic?

No. Traffic between your devices is encrypted with WireGuard keys that stay on those devices. Tailscale's coordination server only exchanges public keys, and its DERP relays only forward packets that are already encrypted.

### Is Tailscale more secure than Cloudflare Tunnel?

They solve different problems. Cloudflare Tunnel is built to publish a service to the internet and protect it at Cloudflare's edge. Tailscale is built to connect your own devices privately, with encryption end to end. For a personal app that only you use, like a finance tracker, Tailscale keeps every third party out of the data path.

### Do I need to open ports on my router for Tailscale?

No. Tailscale uses NAT traversal to connect devices directly, and falls back to encrypted relays when it can't. Nothing on your router needs to change.
