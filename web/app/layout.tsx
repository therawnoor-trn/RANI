import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "RANI — Your AI Queen",
  description: "Your AI. Your workspace. Your queen.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
