import java.math.BigDecimal;

public class PaymentService {
    private final PaymentGateway gateway;

    public PaymentService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public boolean charge(String customerId, BigDecimal amount) {
        return gateway.charge(customerId, amount).isApproved();
    }
}
