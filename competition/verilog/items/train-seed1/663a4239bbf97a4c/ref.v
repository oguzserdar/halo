module core_e1743b_tbl (
    input clk,
    input rst_n,
    input [1:0] x,
    output [2:0] y
);
  reg [2:0] st;
  reg [2:0] o;
  always @(posedge clk) begin
    if (!rst_n) st <= 3'd0;
    else
      case (st)
        3'd0: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd1: case (x) 2'd0: st <= 3'd1; 2'd1: st <= 3'd2; 2'd2: st <= 3'd3; 2'd3: st <= 3'd4; endcase
        3'd2: case (x) 2'd0: st <= 3'd2; 2'd1: st <= 3'd3; 2'd2: st <= 3'd4; 2'd3: st <= 3'd5; endcase
        3'd3: case (x) 2'd0: st <= 3'd3; 2'd1: st <= 3'd4; 2'd2: st <= 3'd5; 2'd3: st <= 3'd6; endcase
        3'd4: case (x) 2'd0: st <= 3'd4; 2'd1: st <= 3'd5; 2'd2: st <= 3'd6; 2'd3: st <= 3'd7; endcase
        3'd5: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd6: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        3'd7: case (x) 2'd0: st <= 3'd0; 2'd1: st <= 3'd1; 2'd2: st <= 3'd2; 2'd3: st <= 3'd3; endcase
        default: st <= 3'd0;
      endcase
  end
  always @* begin
    case (st)
      3'd0: o = 3'd0;
      3'd1: o = 3'd0;
      3'd2: o = 3'd0;
      3'd3: o = 3'd0;
      3'd4: o = 3'd0;
      3'd5: o = 3'd4;
      3'd6: o = 3'd5;
      3'd7: o = 3'd6;
      default: o = 3'd0;
    endcase
  end
  assign y = o;
endmodule

module core_e1743b (
    input clk,
    input rst_n,
    input [1:0] cin,
    output dispense,
    output [1:0] ret
);
  wire [1:0] x_w = {cin};
  wire [2:0] y_w;
  core_e1743b_tbl u_tbl (.clk(clk), .rst_n(rst_n), .x(x_w), .y(y_w));
  assign {dispense, ret} = y_w;
endmodule
