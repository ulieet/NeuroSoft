import { Loader2 } from "lucide-react"

export default function Loading() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background">
      <Loader2 className="h-10 w-10 animate-spin text-[#003e66]" />
      <p className="text-sm font-medium text-muted-foreground animate-pulse">
        Cargando vista...
      </p>
    </div>
  )
}
