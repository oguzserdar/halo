module unit_b6b62e (
    input clk,
    input rst_n,
    input en,
    input din,
    output reg [4:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 5'd0;
    else if (en) q <= {din, q[4:1]};
  end
endmodule
