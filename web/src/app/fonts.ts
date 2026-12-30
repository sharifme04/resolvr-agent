import { Hind_Siliguri } from "next/font/google";

/** One family for both scripts, so mixed English and Bangla text looks even. */
export const appFont = Hind_Siliguri({
  subsets: ["latin", "bengali"],
  weight: ["400", "600"],
  variable: "--font-app",
});
