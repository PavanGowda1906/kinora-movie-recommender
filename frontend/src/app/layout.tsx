import type { Metadata, Viewport } from "next";
import { Inter, Unbounded } from "next/font/google";
import { BottomNav, TopBar } from "@/components/Nav";
import { Providers } from "@/components/Providers";
import "./globals.css";

const inter = Inter({ variable: "--font-inter", subsets: ["latin"], display: "swap" });
const unbounded = Unbounded({ variable: "--font-unbounded", subsets: ["latin"], weight: ["600", "700", "800", "900"], display: "swap" });

export const metadata: Metadata = {
  title: { default: "Kinora — movies picked by AI, for you", template: "%s · Kinora" },
  description: "Discover, rate and get personalised movie recommendations from a hybrid content + collaborative filtering engine.",
  applicationName: "Kinora",
  appleWebApp: { capable: true, title: "Kinora", statusBarStyle: "black-translucent" },
};

export const viewport: Viewport = {
  themeColor: "#09090b",
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${inter.variable} ${unbounded.variable} antialiased`}>
      <body className="min-h-svh">
        <Providers>
          <TopBar />
          <main className="pb-nav">{children}</main>
          <BottomNav />
        </Providers>
      </body>
    </html>
  );
}
