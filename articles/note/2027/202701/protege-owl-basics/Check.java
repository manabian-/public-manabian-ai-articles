import java.io.File;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.HermiT.*;

class Check {
    public static void main(String[] args) throws Exception {
        var manager = OWLManager.createOWLOntologyManager();
        var o = manager.loadOntologyFromOntologyDocument(new File("Shop.owl"));
        var data = manager.getOWLDataFactory();
        String base = o.getOntologyID().getOntologyIRI().get().toString() + "#";
        var product = data.getOWLClass(IRI.create(base + "Product"));
        var laptop = data.getOWLClass(IRI.create(base + "Laptop"));
        var pc = data.getOWLNamedIndividual(IRI.create(base + "PC001"));
        var parent = data.getOWLSubClassOfAxiom(laptop, product);
        var membership = data.getOWLClassAssertionAxiom(product, pc);
        if (!o.containsAxiom(parent) || !o.containsAxiom(data.getOWLClassAssertionAxiom(laptop,pc))
                || o.containsAxiom(membership)) throw new IllegalArgumentException("Expected original Shop.owl");
        String[] names = {"original","removed","restored","explicit","only-product"};
        for (String name : names) {
            if (name.equals("removed")) manager.removeAxiom(o, parent);
            if (name.equals("restored")) manager.addAxiom(o, parent);
            if (name.equals("explicit")) manager.addAxiom(o, membership);
            if (name.equals("only-product")) manager.removeAxiom(o, data.getOWLClassAssertionAxiom(laptop,pc));
            var r = new Reasoner(new Configuration(), o);
            try {
                if (!r.isConsistent()) throw new IllegalStateException(name);
                System.out.printf("CASE %s explicit=%b direct=%b all=%b%n", name, o.containsAxiom(membership),
                    r.getInstances(product,true).containsEntity(pc), r.getInstances(product,false).containsEntity(pc));
                File target = new File(name + ".owl");
                if (target.exists()) throw new IllegalStateException("Output exists: " + target);
                manager.saveOntology(o, IRI.create(target));
            } finally { r.dispose(); }
        }
    }
}
