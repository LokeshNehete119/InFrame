import type { ReactNode } from "react";
import "./style.css";

export const metadata = { title: "InFrame · Video search", description: "Search your local video library by visual description." };

export default function Layout({ children }: { children: ReactNode }) {
  return <html lang="en"><body>{children}</body></html>;
}
