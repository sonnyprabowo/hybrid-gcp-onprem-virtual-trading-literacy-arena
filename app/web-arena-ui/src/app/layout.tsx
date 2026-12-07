import type { Metadata } from "next";
import type { ReactNode } from "react";

export const metadata: Metadata = {
  title: "Virtual Trading & AI Financial-Literacy Arena",
  description:
    "Accessible simulated paper trading on VRTX-SIM, SOLR-SIM, and ACME with EU AI Act Article 50 literacy coaching.",
  metadataBase: new URL("https://arena.example.com"),
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-theme="dark">
      <body
        style={{
          margin: 0,
          fontFamily:
            "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
          backgroundColor: "#0d1117",
          color: "#f0f6fc",
          lineHeight: 1.5,
        }}
      >
        <a className="skip-link" href="#main-content">
          Skip to main workspace
        </a>
        {children}
      </body>
    </html>
  );
}
