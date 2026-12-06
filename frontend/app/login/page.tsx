import { LoginForm } from "@/features/authentication/login-form";
import Image from "next/image";
import rraLogo from "@/src/images/rra-logo.png";

export default function LoginPage() {
  return (
    <main className="min-h-[100svh] bg-[#e8e5e1] px-4 py-3 text-[#172126] sm:px-8 sm:py-4 lg:grid lg:h-[100svh] lg:min-h-0 lg:place-items-center lg:overflow-hidden lg:py-[5svh]">
      <section className="mx-auto grid min-h-[min(680px,calc(100svh-2rem))] w-full max-w-[1440px] overflow-hidden rounded-[22px] bg-white shadow-[0_24px_64px_rgba(31,25,21,.18)] lg:h-[90svh] lg:min-h-0 lg:w-[80vw] lg:max-w-none lg:grid-cols-[1.03fr_.97fr]">
        <aside className="relative isolate flex min-h-[390px] flex-col overflow-hidden bg-[#241f1d] px-7 py-7 text-white sm:min-h-[500px] sm:px-10 sm:py-8 lg:min-h-0 lg:px-[clamp(2.5rem,5vw,5rem)]">
          <div aria-hidden="true" className="pointer-events-none absolute left-1/2 top-[45%] -z-10 aspect-square w-[min(64vw,460px)] -translate-x-1/2 -translate-y-1/2 rounded-full border border-white/[.09] before:absolute before:inset-[13%] before:rounded-full before:border before:border-white/[.07] after:absolute after:inset-[27%] after:rounded-full after:border after:border-white/[.06]" />
          <p className="text-[11px] font-medium tracking-[.18em] text-white/60 sm:text-xs">REPUBLIC OF RWANDA <span className="px-2 text-white/30">/</span> UMURAGE</p>
          <div className="relative z-10 mt-10 max-w-lg sm:mt-14 lg:mt-[clamp(3rem,9vh,6rem)]">
            <p className="mb-4 text-xs uppercase tracking-[.22em] text-white/45">A more thoughtful way to serve</p>
            <h1 className="text-4xl font-medium leading-[1.04] tracking-[-.045em] sm:text-5xl lg:text-[clamp(2.5rem,3.6vw,3.7rem)]">
              Public service,<br />with purpose.
            </h1>
          </div>
          <p className="relative z-10 mt-auto hidden max-w-xs text-xs leading-5 text-white/45 sm:block lg:pt-12">
            A secure workspace for managing legal matters with care, clarity and accountability.
          </p>
        </aside>

        <div className="flex min-h-[530px] flex-col px-7 py-7 sm:px-10 sm:py-8 lg:min-h-0 lg:px-[clamp(2.75rem,5vw,5rem)] lg:py-6">
          <header className="flex items-center justify-between">
            <Image src={rraLogo} alt="Rwanda Revenue Authority — Taxes for Growth and Development" priority unoptimized className="h-12 w-auto" />
            <span className="text-xs text-[#697176]">STAFF ACCESS</span>
          </header>

          <div className="mx-auto my-auto w-full max-w-[380px] py-8 lg:py-4">
            <p className="mb-3 text-xs font-medium uppercase tracking-[.16em] text-[#8a8d8d]">Welcome back</p>
            <h2 className="mb-2 text-[2.2rem] font-medium tracking-[-.055em] sm:text-[2.6rem]">Sign in</h2>
            <p className="mb-7 text-sm leading-6 text-[#737a7e]">Use your government account to continue to your workspace.</p>
            <LoginForm />
            <p className="mt-5 text-center text-xs leading-5 text-[#626b70]">
              Need an account or forgot your password? Contact your authorized UMURAGE administrator to request an account or a one-time password reset link.
            </p>
            <p className="mt-2 text-center text-[11px] leading-5 text-[#81878a]">
              Access is restricted to authorized personnel. Email delivery is not configured.
            </p>
          </div>

          <footer className="flex items-center justify-between border-t border-[#ececea] pt-5 text-[11px] text-[#858a8c]">
            <span>© {new Date().getFullYear()} UMURAGE</span>
            <span>Rwanda <span aria-hidden="true" className="px-1.5">·</span> Secure access</span>
          </footer>
        </div>
      </section>
    </main>
  );
}
