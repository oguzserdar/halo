module cell_d4f575 (
    input clk,
    input rst_n,
    input en,
    output reg [8:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 9'd15;
    else if (en) q <= {q[0], q[8:1]} ^ ({9{q[0]}} & 9'b000001100);
  end
endmodule
