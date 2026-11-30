import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-inter",
});

export const metadata: Metadata = {
  title: "GlassOS 2.0 — A Linux desktop with glass built in",
  description:
    "GlassOS is a Debian 13 desktop for 64-bit PCs, with a custom frosted-glass interface, everyday apps, and Glass Lens.",
  applicationName: "GlassOS",
  openGraph: {
    title: "GlassOS 2.0",
    description: "A Linux desktop with glass built in.",
    type: "website",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className={inter.variable}>{children}</body>
    </html>
  );
}
