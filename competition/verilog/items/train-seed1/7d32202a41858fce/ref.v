module logic_9ff708 (
    input clk,
    input rst_n,
    input en,
    output reg [7:0] q
);
  wire fb = q[0] ^ q[1] ^ q[2];
  always @(posedge clk) begin
    if (!rst_n) q <= 8'd56;
    else if (en) q <= {fb, q[7:1]};
  end
endmodule
