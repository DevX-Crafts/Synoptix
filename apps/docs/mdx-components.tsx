import type { MDXComponents } from "mdx/types";
import Link from "next/link";
import { CodeBlock } from "./src/components/code-block";

export function useMDXComponents(components: MDXComponents): MDXComponents {
  return {
    h1: (props) => <h1 className="doc-h1" {...props} />,
    h2: (props) => <h2 className="doc-h2" {...props} />,
    h3: (props) => <h3 className="doc-h3" {...props} />,
    a: ({ href, ...props }) => {
      if (href?.startsWith("/")) {
        return <Link className="doc-link" href={href} {...props} />;
      }
      return <a className="doc-link" href={href} {...props} />;
    },
    code: (props) => <code className="doc-code" {...props} />,
    pre: CodeBlock,
    table: (props) => <div className="doc-table-wrap"><table {...props} /></div>,
    ...components,
  };
}
