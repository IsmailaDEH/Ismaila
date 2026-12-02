/** Markdown scientifique : GFM + équations LaTeX (KaTeX), rendu sans HTML brut (sûr). */
import katex from "katex";
import ReactMarkdown from "react-markdown";
import rehypeKatex from "rehype-katex";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import clsx from "clsx";
import type { Components } from "react-markdown";

export function Markdown({ children, className, components }: { children: string; className?: string; components?: Components }) {
  return (
    <div className={clsx("qn-prose", className)}>
      <ReactMarkdown remarkPlugins={[remarkGfm, remarkMath]} rehypePlugins={[[rehypeKatex, { throwOnError: false, strict: false }]]} components={components}>
        {children}
      </ReactMarkdown>
    </div>
  );
}

/** Une formule LaTeX isolée (mode display par défaut). */
export function Tex({ children, inline = false, className }: { children: string; inline?: boolean; className?: string }) {
  const html = katex.renderToString(children, { displayMode: !inline, throwOnError: false, strict: false, output: "htmlAndMathml" });
  return <span className={clsx(inline ? "" : "block overflow-x-auto", className)} dangerouslySetInnerHTML={{ __html: html }} />;
}
