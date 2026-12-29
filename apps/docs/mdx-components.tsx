import type { MDXComponents } from "mdx/types";

export function useMDXComponents(components: MDXComponents): MDXComponents {
  return {
    h1: (props) => <h1 className="doc-h1" {...props} />,
    h2: (props) => <h2 className="doc-h2" {...props} />,
    h3: (props) => <h3 className="doc-h3" {...props} />,
    a: (props) => <a className="doc-link" {...props} />,
    code: (props) => <code className="doc-code" {...props} />,
    pre: (props) => <pre className="doc-pre" {...props} />,
    table: (props) => <div className="doc-table-wrap"><table {...props} /></div>,
    ...components,
  };
}
