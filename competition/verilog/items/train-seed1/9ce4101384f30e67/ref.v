module logic_70865b (
    input clk,
    input rst_n,
    input en,
    input din,
    output reg [7:0] q
);
  always @(posedge clk) begin
    if (!rst_n) q <= 8'd0;
    else if (en) q <= {din, q[7:1]};
  end
endmodule
