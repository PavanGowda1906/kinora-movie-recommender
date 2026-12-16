"use client";

import { GoogleAuthProvider, onAuthStateChanged, signInWithPopup, signInWithRedirect, signOut, type User } from "firebase/auth";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { mutate } from "swr";
import { api, resetGuest } from "./api";
import { firebaseAuth, firebaseConfigured } from "./firebase";
import { toast } from "./toast";

type AuthState = {
  ready: boolean;
  firebaseUser: User | null;
  configured: boolean;
  signIn: () => Promise<void>;
  signOutUser: () => Promise<void>;
};

const Ctx = createContext<AuthState | null>(null);

/** Revalidate everything user-specific after identity changes. */
const refreshAll = () => mutate(() => true, undefined, { revalidate: true });

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [ready, setReady] = useState(!firebaseConfigured);
  const [firebaseUser, setUser] = useState<User | null>(null);

  useEffect(() => {
    const auth = firebaseAuth();
    if (!auth) return;
    return onAuthStateChanged(auth, (u) => {
      setUser(u);
      setReady(true);
      refreshAll();
    });
  }, []);

  const signIn = useCallback(async () => {
    const auth = firebaseAuth();
    if (!auth) {
      toast("Google sign-in turns on once Firebase keys are added. You're in guest mode for now.");
      return;
    }
    const provider = new GoogleAuthProvider();
    provider.setCustomParameters({ prompt: "select_account" });
    try {
      await signInWithPopup(auth, provider);
    } catch (e: unknown) {
      const code = (e as { code?: string }).code ?? "";
      if (code === "auth/popup-blocked" || code === "auth/operation-not-supported-in-this-environment") {
        await signInWithRedirect(auth, provider);
        return;
      }
      if (code !== "auth/popup-closed-by-user" && code !== "auth/cancelled-popup-request") toast("Sign-in failed. Try again.");
      return;
    }
    try {
      await api("/auth/merge", { method: "POST" }); // carry guest ratings over
      resetGuest();
    } catch {}
    toast("Signed in. Your ratings came with you ✨");
    refreshAll();
  }, []);

  const signOutUser = useCallback(async () => {
    const auth = firebaseAuth();
    if (auth) await signOut(auth);
    refreshAll();
  }, []);

  const value = useMemo(
    () => ({ ready, firebaseUser, configured: firebaseConfigured, signIn, signOutUser }),
    [ready, firebaseUser, signIn, signOutUser],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAuth outside AuthProvider");
  return v;
}
