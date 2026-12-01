import Link from "next/link";
import { ArrowRight } from "lucide-react";
import type { Service } from "@/lib/types";
import { formatPrice } from "@/lib/format";

export function ServiceCard({ service }: { service: Service }) {
  return (
    <article className="service-card">
      <div className="service-card-head">
        <span>Service {String(service.id).padStart(2, "0")}</span>
        <span>Available</span>
      </div>
      <h3>{service.name}</h3>
      <p>{service.description || "Details available when you view this service."}</p>
      <div className="service-card-foot">
        <span>
          {service.duration_minutes} min
          <span aria-hidden="true"> · </span>
          <span className="service-price">{formatPrice(service.price)}</span>
        </span>
        <Link className="text-link" href={`/services/${service.id}`}>
          Details <ArrowRight aria-hidden="true" size={15} />
        </Link>
      </div>
    </article>
  );
}
