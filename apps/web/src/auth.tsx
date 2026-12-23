import { UserCircleIcon } from "@phosphor-icons/react/UserCircle";
import { frFR } from "@clerk/localizations";
import {
  ClerkProvider,
  SignInButton,
  UserButton,
  useAuth,
  useClerk,
} from "@clerk/react";
import { createContext, useContext, type ReactNode } from "react";
import { Button } from "./components/ui/button";
import { env } from "./env";

interface Account {
  configured: boolean;
  isLoaded: boolean;
  isSignedIn: boolean;
  isAdmin: boolean;
  userId: string | null;
  sessionId: string | null;
  getToken: () => Promise<string | null>;
}

const AccountContext = createContext<Account>({
  configured: false,
  isLoaded: true,
  isSignedIn: false,
  isAdmin: false,
  userId: null,
  sessionId: null,
  getToken: () => Promise.resolve(null),
});

export function useAccount() {
  return useContext(AccountContext);
}

function ClerkAccount({ children }: { children: ReactNode }) {
  const { isLoaded, isSignedIn, userId, sessionId, sessionClaims } = useAuth();
  const clerk = useClerk();

  const account: Account = {
    configured: true,
    isLoaded,
    isSignedIn: Boolean(isSignedIn),
    isAdmin: sessionClaims?.homepedia_role === "admin",
    userId: userId ?? null,
    sessionId: sessionId ?? null,
    async getToken() {
      const session = clerk.session;

      if (!session || session.id !== sessionId) return null;
      const token = await session.getToken();

      return clerk.session?.id === sessionId ? token : null;
    },
  };

  return (
    <AccountContext.Provider value={account}>
      {children}
    </AccountContext.Provider>
  );
}

export function AccountProvider({ children }: { children: ReactNode }) {
  const publishableKey = env.VITE_CLERK_PUBLISHABLE_KEY;

  if (!publishableKey) return children;

  return (
    <ClerkProvider publishableKey={publishableKey} localization={frFR}>
      <ClerkAccount>{children}</ClerkAccount>
    </ClerkProvider>
  );
}

export function AccountButton() {
  const account = useAccount();

  if (!account.configured || !account.isLoaded) return null;

  return account.isSignedIn ? (
    <UserButton />
  ) : (
    <SignInButton mode="modal">
      <Button type="button" variant="outline">
        <UserCircleIcon className="lg:hidden" />
        <span className="max-lg:sr-only">Se connecter</span>
      </Button>
    </SignInButton>
  );
}
