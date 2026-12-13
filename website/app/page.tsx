import Image from "next/image";
import { DesktopPreview } from "@/app/components/desktop-preview";
import { SiteHeader } from "@/app/components/site-header";

const RELEASE_URL = "https://github.com/Caleb-Goodnite/GlassOS/releases/tag/v2.0.0";
const ISO_URL = "https://github.com/Caleb-Goodnite/GlassOS/releases/download/v2.0.0/GlassOS-2.0.0-amd64.iso";
const CHECKSUM_URL = "https://github.com/Caleb-Goodnite/GlassOS/releases/download/v2.0.0/GlassOS-2.0.0-amd64.iso.sha256";
const SOURCE_URL = "https://github.com/Caleb-Goodnite/GlassOS";
const README_URL = "https://github.com/Caleb-Goodnite/GlassOS/blob/main/README.md";

const includedApps = [
  { name: "Browser", src: "/icons/glass-browser.svg" },
  { name: "Files", src: "/icons/glass-files.svg" },
  { name: "Calculator", src: "/icons/glass-calculator.svg" },
  { name: "Sound Packs", src: "/icons/glass-sounds.svg" },
  { name: "Glass Lens", src: "/icons/glass-lens.svg" },
  { name: "Settings", src: "/icons/glass-settings.svg" },
  { name: "App Store", src: "/icons/glass-store.svg" },
];

export default function Home() {
  return (
    <>
      <a className="skip-link" href="#main">Skip to content</a>
      <main id="main">
        <section className="hero" id="top">
          <Image className="hero-wallpaper" src="/prism.jpg" alt="" fill priority sizes="100vw" />
          <div className="hero-shade" aria-hidden="true" />

          <div className="page-width hero-inner">
            <SiteHeader />
            <div className="hero-grid">
              <div className="hero-copy">
                <p className="release-line"><span className="release-pip" />GlassOS 2.0 · PC release</p>
                <h1>A Linux desktop<br /><span>with glass built in.</span></h1>
                <p className="hero-description">
                  GlassOS is based on Debian 13. Its custom glass interface, everyday apps,
                  and Glass Lens come together in one installable image for 64-bit PCs.
                </p>
                <div className="hero-actions">
                  <a className="button button-primary" href={ISO_URL}>
                    <span>Download for PC</span><span className="button-arrow" aria-hidden="true">↓</span>
                  </a>
                  <a className="button button-quiet" href={RELEASE_URL}>
                    Release notes <span aria-hidden="true">↗</span>
                  </a>
                </div>
                <div className="download-meta">
                  <span>64-bit Intel / AMD</span><i />
                  <span>918 MiB</span><i />
                  <a href={CHECKSUM_URL}>SHA-256</a>
                </div>
              </div>

              <DesktopPreview />
            </div>
            <div className="hero-footnote">
              <span>Based on Debian 13 · desktop by GlassOS</span>
              <a href="#desktop">Explore the desktop <span aria-hidden="true">↓</span></a>
            </div>
          </div>
        </section>

        <section className="desktop-section page-width" id="desktop">
          <div className="section-marker"><span>01</span><span>The desktop</span></div>
          <div className="desktop-intro">
            <h2>The whole desktop<br />speaks the same visual language.</h2>
            <p>
              Windows, menus, Settings, the top bar, and the dock share a dark-tinted glass
              treatment over the wallpaper. The Clear to Frosted control changes blur and tint
              together, while keeping text readable.
            </p>
          </div>
          <dl className="system-strip">
            <div><dt>System</dt><dd>Debian 13</dd></div>
            <div><dt>Desktop</dt><dd>Hyprland · Waybar</dd></div>
            <div><dt>Apps</dt><dd>GlassOS + Flathub</dd></div>
          </dl>
        </section>

        <section className="inside-section" id="inside">
          <div className="page-width">
            <div className="inside-heading">
              <div className="section-marker"><span>02</span><span>What makes it different</span></div>
              <h2>Linux, with a point of view.</h2>
              <p>
                The wallpaper, glass surfaces, and tools are designed together. Each tool stays
                useful when you open it and quiet when you don’t.
              </p>
            </div>

            <div className="feature-rows">
              <article className="feature-row">
                <span className="feature-number">01</span>
                <div className="feature-copy">
                  <h3>See what the hardware is doing.</h3>
                  <p>
                    Glass Lens separates processor and memory use by apps, desktop, system, and
                    kernel. Open it when you want the detail; the top bar stays free of constant
                    performance numbers.
                  </p>
                </div>
                <div className="feature-visual lens-stamp" aria-hidden="true">
                  <span className="stamp-ring"><i /></span>
                  <span className="stamp-label">CPU <b>·</b> Memory</span>
                  <span className="stamp-caption">Apps / Desktop / System / Kernel</span>
                </div>
              </article>

              <article className="feature-row">
                <span className="feature-number">02</span>
                <div className="feature-copy">
                  <h3>Change the controls to suit you.</h3>
                  <p>
                    Pick a Windows, macOS, Linux, or GlassOS keyboard shortcut set, then rebind
                    individual actions. Set the dock size, icon style, and glass level in Settings.
                  </p>
                </div>
                <div className="feature-visual key-stamp" aria-hidden="true">
                  <span className="keycap">⌘</span><span className="keycap">⌥</span><span className="keycap keycap-wide">Space</span>
                  <span className="key-caption">Keyboard Shortcuts · Custom</span>
                </div>
              </article>

              <article className="feature-row">
                <span className="feature-number">03</span>
                <div className="feature-copy">
                  <h3>Start with the everyday tools.</h3>
                  <p>
                    GlassOS includes its Browser, Files, Calculator, Settings, Sound Packs,
                    Glass Lens, and an App Store for Flathub. Firefox ESR, Mousepad, and a
                    terminal are there too.
                  </p>
                </div>
                <ul className="app-shelf" aria-label="Apps included with GlassOS">
                  {includedApps.map((app) => (
                    <li className="app-shelf-item" key={app.name}>
                      <Image src={app.src} alt="" width={38} height={38} />
                      <span>{app.name}</span>
                    </li>
                  ))}
                </ul>
              </article>
            </div>
          </div>
        </section>

        <section className="install-section page-width" id="install">
          <div className="install-heading">
            <div>
              <div className="section-marker"><span>03</span><span>Get started</span></div>
              <h2>Take it for a spin.</h2>
              <p>Download the PC image, make a USB installer, and boot into GlassOS.</p>
            </div>
            <a className="button button-primary install-download" href={ISO_URL}>
              <span>Download GlassOS 2.0</span><span className="button-arrow" aria-hidden="true">↓</span>
            </a>
          </div>

          <ol className="install-steps">
            <li><span>01</span><div><strong>Get the amd64 image</strong><p>For 64-bit Intel and AMD computers. The ISO is 918 MiB.</p></div></li>
            <li><span>02</span><div><strong>Write it to a USB stick</strong><p>Use balenaEtcher, Rufus, or <code>dd</code>. The USB drive should be 4 GB or larger.</p></div></li>
            <li><span>03</span><div><strong>Boot from USB</strong><p>Turn off Secure Boot, then choose Try GlassOS or Install GlassOS from the boot menu.</p></div></li>
          </ol>

          <div className="install-warning">
            <span className="warning-mark" aria-hidden="true">!</span>
            <p><strong>Before installing:</strong> the installer erases the entire disk you select. Back up its files first. Installing beside Windows on the same disk is not supported yet.</p>
          </div>

          <div className="integrity-row">
            <div>
              <span className="integrity-label">Download integrity</span>
              <code>SHA-256&nbsp; 9889fa55…1a4af9fa</code>
            </div>
            <a href={CHECKSUM_URL}>Download checksum <span aria-hidden="true">↗</span></a>
          </div>
        </section>

        <section className="compat-section page-width" aria-labelledby="compat-heading">
          <div>
            <div className="section-marker"><span>04</span><span>Before you install</span></div>
            <h2 id="compat-heading">A few hardware notes.</h2>
          </div>
          <div className="compat-notes">
            <p><strong>PC image:</strong> 64-bit Intel and AMD. ARM builds are not included in this release.</p>
            <p><strong>Graphics:</strong> Intel and AMD use Mesa. NVIDIA uses the basic Nouveau driver; the proprietary driver is not included.</p>
            <p><strong>Wi-Fi:</strong> common firmware is included. Some wireless chips need an additional Debian firmware package.</p>
          </div>
        </section>

        <footer className="site-footer page-width">
          <a className="footer-brand" href="#top">
            <Image src="/glassos-mark.png" alt="" width={30} height={30} />
            <span>GlassOS</span>
          </a>
          <span className="footer-copy">A Debian desktop, shaped by glass.</span>
          <nav aria-label="Footer navigation">
            <a href={SOURCE_URL} target="_blank" rel="noreferrer">Source</a>
            <a href={README_URL} target="_blank" rel="noreferrer">Documentation</a>
            <a href={RELEASE_URL} target="_blank" rel="noreferrer">Release 2.0.0</a>
          </nav>
        </footer>
      </main>
    </>
  );
}
