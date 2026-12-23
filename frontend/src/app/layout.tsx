import type { Metadata } from "next";
import { brandConfig } from "@/config/brand.config";
import "./globals.css";

export const metadata: Metadata = {
  title: `${brandConfig.brand.name} — ${brandConfig.brand.ethicsBadge}`,
  description: brandConfig.brand.shortDescription,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="id">
      <body>{children}</body>
    </html>
  );
}
