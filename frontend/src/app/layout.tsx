import type { Metadata } from "next";
import { Poppins } from "next/font/google";
import { AuthProvider } from "@/components/auth/AuthProvider";
import "./globals.css";

const poppins = Poppins({
  variable: "--font-poppins",
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  display: "swap",
});

export const metadata: Metadata = {
  title:
    "RetinaRisk AI - Explainable Diabetic Retinopathy and CardioVascular Risk Screening & Triage",
  description:
    "Clinical decision-support prototype combining Hybrid CNN-CBAM 5-stage ICDR grading, retinal quality gating, Grad-CAM explainability UI, and citation-grounded Clinical RAG.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${poppins.variable} h-full antialiased`}>
      <body className="min-h-full flex flex-col bg-[#F8FAFC] text-[#0F172A] font-sans">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
