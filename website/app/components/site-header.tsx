import Image from "next/image";

const RELEASE_URL = "https://github.com/Caleb-Goodnite/GlassOS/releases/tag/v2.0.0";

export function SiteHeader() {
  return (
    <header className="site-header">
      <a className="brand" href="#top" aria-label="GlassOS home">
        <Image src="/glassos-mark.png" alt="" width={38} height={38} priority />
        <span className="brand-name">GlassOS</span>
        <span className="brand-version">2.0</span>
      </a>

      <nav className="main-nav" aria-label="Main navigation">
        <a href="#desktop">The desktop</a>
        <a href="#inside">What makes it different</a>
        <a href="#install">Install</a>
      </nav>

      <a className="header-link" href={RELEASE_URL}>
        GitHub release <span aria-hidden="true">↗</span>
      </a>
    </header>
  );
}
