import type { Metadata, Viewport } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "FUT Intelligence | Football Analysis",
  description: "Evidence-led football match probabilities, transparent analysis and prediction tracking.",
  applicationName: "FUT Intelligence",
  robots: { index: false, follow: false }
};

export const viewport: Viewport = {
  themeColor: "#0b1512",
  width: "device-width",
  initialScale: 1
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
