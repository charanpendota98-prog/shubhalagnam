import NotFoundPanel from "@/components/NotFoundPanel";

/**
 * The English catch-all renders the English panel.
 *
 * It used to re-export the Telugu not-found component, so an English URL answered 404
 * with a Telugu <h1> - "ఈ పేజీ దొరకలేదు (404)" on a page a lost English-speaking visitor
 * was reading. The metadata below was already English, which is how the mismatch survived:
 * the title was right and only the panel was wrong. Three routes had this shape (this one,
 * /en/castes and the Telugu re-exports behind them), and each was invisible until someone
 * loaded the English URL.
 */
export default function MissingRoute() {
  return <NotFoundPanel lang="en" />;
}
export const metadata={title:"Page not found",alternates:{canonical:null}};
