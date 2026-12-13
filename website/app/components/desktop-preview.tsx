import Image from "next/image";

const apps = [
  { name: "Files", src: "/icons/glass-files.svg" },
  { name: "Browser", src: "/icons/glass-browser.svg" },
  { name: "Calculator", src: "/icons/glass-calculator.svg" },
  { name: "Glass Lens", src: "/icons/glass-lens.svg" },
  { name: "Settings", src: "/icons/glass-settings.svg" },
  { name: "App Store", src: "/icons/glass-store.svg" },
];

export function DesktopPreview() {
  return (
    <figure className="desktop-figure">
      <div
        className="desktop-screen"
        role="img"
        aria-label="Illustration of the GlassOS desktop with Glass Lens open"
      >
        <div className="screen-menubar">
          <div className="screen-menu-left">
            <span className="screen-symbol" aria-hidden="true" />
            <strong>GlassOS</strong>
            <span>Glass Lens</span>
            <span>File</span>
            <span>View</span>
          </div>
          <div className="screen-menu-right">
            <span className="menu-signal" aria-hidden="true">◉</span>
            <span>Tue 10:42 PM</span>
          </div>
        </div>

        <div className="lens-window">
          <div className="lens-titlebar">
            <span className="traffic-lights" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
            <strong>Glass Lens</strong>
            <span className="window-menu" aria-hidden="true">•••</span>
          </div>
          <div className="lens-content">
            <div className="lens-heading">
              <div>
                <p className="lens-overline">Glass Lens</p>
                <h2>Where the computer is working</h2>
              </div>
              <span className="sample-tag">Illustration</span>
            </div>

            <div className="meter-row">
              <div className="meter-card">
                <div className="meter-ring cpu-ring">
                  <span><strong>18%</strong><small>CPU</small></span>
                </div>
                <div className="meter-label"><span className="meter-dot cpu-dot" />Processor</div>
              </div>
              <div className="meter-card">
                <div className="meter-ring memory-ring">
                  <span><strong>42%</strong><small>Memory</small></span>
                </div>
                <div className="meter-label"><span className="meter-dot memory-dot" />Memory</div>
              </div>
              <div className="usage-list">
                <div><span><i className="usage-dot app-dot" />Apps</span><b>Running now</b></div>
                <div><span><i className="usage-dot desktop-dot" />Desktop</span><b>GlassOS</b></div>
                <div><span><i className="usage-dot system-dot" />System</span><b>Debian</b></div>
                <div><span><i className="usage-dot kernel-dot" />Kernel</span><b>Linux</b></div>
              </div>
            </div>
            <p className="sample-note">Example readings · Glass Lens updates while open</p>
          </div>
        </div>

        <div className="screen-dock" aria-label="GlassOS app dock">
          {apps.map((app) => (
            <span className="dock-icon" key={app.name} title={app.name}>
              <Image src={app.src} alt="" width={40} height={40} />
            </span>
          ))}
          <span className="dock-divider" aria-hidden="true" />
          <span className="dock-launcher" aria-hidden="true"><i /><i /><i /><i /></span>
        </div>
      </div>
      <figcaption>
        <span><b>Glass Lens</b> · a system view built into the desktop</span>
        <span className="caption-index">PREVIEW</span>
      </figcaption>
    </figure>
  );
}
