import { LoginForm } from "@/features/authentication/login-form";

export default function LoginPage() {
  return (
    <main className="flex min-h-screen items-center justify-center px-4">
      <section className="w-full max-w-md rounded-lg bg-white p-8 shadow-md">
        <div className="mb-6">
          <p className="text-sm font-semibold text-blue">UMURAGE</p>
          <h1 className="mt-1 text-2xl font-bold text-ink">Prototype sign in</h1>
        </div>
        <LoginForm />
      </section>
    </main>
  );
}
