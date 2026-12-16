import type React from "react"
import type { Metadata } from "next"
import { GeistSans } from "geist/font/sans"
import { GeistMono } from "geist/font/mono"
import { Analytics } from "@vercel/analytics/next"
import { Suspense } from "react"
import { AppDialogProvider } from "@/components/app-dialog-provider"
import { PrivacyProvider } from "@/components/privacy-provider"
import { ImportJobProvider } from "@/components/import-job-provider"
import { Toaster } from "@/components/ui/toaster"
import "./globals.css"

export const metadata: Metadata = {
  title: "NeuroDatAR - Sistema de Gestión de Historias Clínicas",
  description: "Sistema profesional para la gestión de historias clínicas neurológicas",
  
  icons: {
    icon: "/favicon.png",
    shortcut: "/favicon.png",
    apple: "/favicon.png",
  },
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="es">
      <body className={`font-sans ${GeistSans.variable} ${GeistMono.variable} antialiased`}>
        <PrivacyProvider>
          <ImportJobProvider>
            <AppDialogProvider>
              <Suspense fallback={null}>{children}</Suspense>
              <Toaster />
            </AppDialogProvider>
          </ImportJobProvider>
        </PrivacyProvider>
        <Analytics />
      </body>
    </html>
  )
}