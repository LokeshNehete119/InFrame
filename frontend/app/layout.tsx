import type { ReactNode } from "react";
import "./style.css";

export const metadata = {
  title: "InFrame · Video search",
  description:
    "Search local video by scene, dialogue, sound and on-screen text.",
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
