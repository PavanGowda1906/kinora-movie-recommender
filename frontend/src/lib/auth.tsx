"use client";

import { GoogleAuthProvider, onAuthStateChanged, signInWithPopup, signInWithRedirect, signOut, type User } from "firebase/auth";
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { mutate } from "swr";
import { api, hasGuest, resetGuest } from "./api";
import { firebaseAuth, firebaseConfigured } from "./firebase";
import { toast } from "./toast";
import type { Me } from "./types";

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
    return onAuthStateChanged(auth, async (u) => {
      setUser(u);
      setReady(true);
      if (u && hasGuest()) {
        // First request after sign-in (popup or redirect): verify with the API and carry guest activity over.
        try {
          const me = await api<Me>("/auth/merge", { method: "POST", withGuest: true });
          if (me.user.kind === "google") {
            resetGuest();
            toast(`Signed in as ${me.user.name ?? "you"}. Your ratings came with you ✨`);
          } else {
            toast("Signed in with Google, but the server couldn't verify it. Check FIREBASE_PROJECT_ID in backend/.env.");
          }
        } catch {
          toast("Signed in, but the server is unreachable.");
        }
      }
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
    const started = Date.now();
    try {
      await signInWithPopup(auth, provider);
    } catch (e: unknown) {
      const code = (e as { code?: string }).code ?? "";
      if (code === "auth/popup-blocked" || code === "auth/operation-not-supported-in-this-environment") {
        await signInWithRedirect(auth, provider);
        return;
      }
      // Firebase's popup closes itself (and reports only "closed by user") when this host
      // isn't an authorized domain, e.g. opening the app via an IP address from a phone.
      const quickClose = code === "auth/popup-closed-by-user" && Date.now() - started < 20000 && window.location.hostname !== "localhost";
      if (code === "auth/unauthorized-domain" || quickClose) {
        toast(`If the Google window closed by itself: sign-in isn't enabled for ${window.location.hostname} yet. Add it in Firebase → Authentication → Settings → Authorized domains, or open the app via localhost.`);
        return;
      }
      if (code !== "auth/popup-closed-by-user" && code !== "auth/cancelled-popup-request") toast("Sign-in failed. Try again.");
    }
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
