import { ButtonLink } from "@/components/Button";

export default function NotFoundPage() {
  return (
    <main className="mx-auto flex min-h-dvh max-w-xl flex-col items-start justify-center gap-4 px-4">
      <h1 className="display text-display-md">Page not found</h1>
      <p className="text-umber">This page does not exist, or your role cannot open it.</p>
      <ButtonLink to="/" variant="primary">
        Go home
      </ButtonLink>
    </main>
  );
}
