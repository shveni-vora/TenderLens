import { Bookmark, BookmarkCheck, Building2, Calendar, IndianRupee, MapPin, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import type { DemoTender } from "@/data/demoTenders";

interface TenderCardProps {
  tender: DemoTender;
  isShortlisted: boolean;
  onToggleShortlist: (id: string) => void;
}

export function TenderCard({ tender, isShortlisted, onToggleShortlist }: TenderCardProps) {
  return (
    <Card className="flex flex-col justify-between transition-shadow hover:shadow-md dark:border-slate-800 dark:bg-slate-900">
      <CardHeader className="space-y-3 pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge variant="navy">{tender.dataSource}</Badge>
            <Badge variant="teal">{tender.category}</Badge>
            {tender.isDemo && <Badge variant="demo">DEMO</Badge>}
          </div>
          {typeof tender.matchScore === "number" && (
            <Badge variant="teal" className="font-semibold">
              <Sparkles className="h-3 w-3" />
              {tender.matchScore}% Match
            </Badge>
          )}
        </div>

        <div>
          <Link
            to={`/tenders/${tender.id}`}
            className="line-clamp-2 text-base font-semibold text-slate-900 hover:text-teal-700 dark:text-slate-100 dark:hover:text-teal-400"
          >
            {tender.title}
          </Link>
          <p className="mt-1 flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-400">
            <Building2 className="h-3.5 w-3.5 shrink-0" />
            <span className="truncate">{tender.issuingOrganization}</span>
          </p>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        <p className="line-clamp-2 text-sm text-slate-600 dark:text-slate-300">
          {tender.shortSummary}
        </p>

        <div className="grid grid-cols-2 gap-2.5 rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800/60">
          <div>
            <span className="text-slate-500 dark:text-slate-400">Est. Value</span>
            <p className="mt-0.5 flex items-center gap-1 font-semibold text-slate-900 dark:text-slate-100">
              <IndianRupee className="h-3 w-3 text-teal-600" />
              {tender.estimatedValueInr.replace("₹", "")}
            </p>
          </div>
          <div>
            <span className="text-slate-500 dark:text-slate-400">EMD Amount</span>
            <p className="mt-0.5 font-semibold text-slate-900 dark:text-slate-100">
              {tender.emdAmountInr}
            </p>
          </div>
          <div>
            <span className="text-slate-500 dark:text-slate-400">Location</span>
            <p className="mt-0.5 flex items-center gap-1 truncate text-slate-700 dark:text-slate-200">
              <MapPin className="h-3 w-3 shrink-0 text-slate-400" />
              {tender.location}
            </p>
          </div>
          <div>
            <span className="text-slate-500 dark:text-slate-400">Deadline</span>
            <p className="mt-0.5 flex items-center gap-1 font-medium text-slate-800 dark:text-slate-200">
              <Calendar className="h-3 w-3 shrink-0 text-teal-600" />
              {tender.submissionDeadline}{" "}
              <span className="text-teal-700 dark:text-teal-400">({tender.remainingDays}d left)</span>
            </p>
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 pt-1">
          <Button
            type="button"
            variant={isShortlisted ? "default" : "outline"}
            size="sm"
            onClick={() => onToggleShortlist(tender.id)}
            aria-label={isShortlisted ? "Remove from shortlist" : "Shortlist tender"}
          >
            {isShortlisted ? (
              <>
                <BookmarkCheck className="h-4 w-4" /> Shortlisted
              </>
            ) : (
              <>
                <Bookmark className="h-4 w-4" /> Shortlist
              </>
            )}
          </Button>
          <Link to={`/tenders/${tender.id}`}>
            <Button type="button" variant="outline" size="sm">
              View Details
            </Button>
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
