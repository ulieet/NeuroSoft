"use client"

import React, { createContext, useCallback, useContext, useRef, useState } from "react"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"

export interface ConfirmOptions {
  title: string
  description: string
  confirmLabel?: string
  cancelLabel?: string
  variant?: "default" | "destructive"
}

export interface AlertOptions {
  title: string
  description: string
  confirmLabel?: string
}

interface DialogState {
  open: boolean
  mode: "confirm" | "alert"
  title: string
  description: string
  confirmLabel: string
  cancelLabel: string
  variant: "default" | "destructive"
}

interface AppDialogContextValue {
  confirm: (options: ConfirmOptions) => Promise<boolean>
  alert: (options: AlertOptions) => Promise<void>
}

const AppDialogContext = createContext<AppDialogContextValue | null>(null)

export function AppDialogProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<DialogState>({
    open: false,
    mode: "confirm",
    title: "",
    description: "",
    confirmLabel: "Confirmar",
    cancelLabel: "Cancelar",
    variant: "default",
  })

  const resolverRef = useRef<((value: boolean) => void) | null>(null)

  const finish = useCallback((result: boolean) => {
    setState((prev) => ({ ...prev, open: false }))
    const resolve = resolverRef.current
    resolverRef.current = null
    if (resolve) resolve(result)
  }, [])

  const confirm = useCallback((options: ConfirmOptions): Promise<boolean> => {
    return new Promise<boolean>((resolve) => {
      resolverRef.current = resolve
      setState({
        open: true,
        mode: "confirm",
        title: options.title,
        description: options.description,
        confirmLabel: options.confirmLabel ?? "Confirmar",
        cancelLabel: options.cancelLabel ?? "Cancelar",
        variant: options.variant ?? "default",
      })
    })
  }, [])

  const alert = useCallback((options: AlertOptions): Promise<void> => {
    return new Promise<void>((resolve) => {
      resolverRef.current = () => resolve()
      setState({
        open: true,
        mode: "alert",
        title: options.title,
        description: options.description,
        confirmLabel: options.confirmLabel ?? "Aceptar",
        cancelLabel: "",
        variant: "default",
      })
    })
  }, [])

  return (
    <AppDialogContext.Provider value={{ confirm, alert }}>
      {children}
      <AlertDialog
        open={state.open}
        onOpenChange={(open) => {
          if (!open && state.open) finish(false)
        }}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{state.title}</AlertDialogTitle>
            <AlertDialogDescription className="whitespace-pre-line">
              {state.description}
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            {state.mode === "confirm" && (
              <AlertDialogCancel onClick={() => finish(false)}>
                {state.cancelLabel}
              </AlertDialogCancel>
            )}
            <AlertDialogAction
              onClick={() => finish(true)}
              className={
                state.variant === "destructive"
                  ? "bg-destructive text-destructive-foreground hover:bg-destructive/90"
                  : undefined
              }
            >
              {state.confirmLabel}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </AppDialogContext.Provider>
  )
}

export function useAppDialog(): AppDialogContextValue {
  const ctx = useContext(AppDialogContext)
  if (!ctx) {
    throw new Error("useAppDialog debe usarse dentro de AppDialogProvider")
  }
  return ctx
}
